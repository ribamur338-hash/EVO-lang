"""Escalating retry prompts: deterministic context and mocked resume."""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evo_bench import campaign,repair_compare
from evo_bench.runner import load_suite,render_prompt
from evo_bench.trials import make_plan,validate_plan,digest,canonical
from evo_bench.repair_context import repair_text,freeze_escalating,starter_from_text

IMAGE="sha256:"+"a"*64

def prior(candidate,attempt=1,verdict="fail"):
    return {"record":{"verdict":verdict,"attempt":attempt},"result":{"candidate":candidate}}

def rehash(plan):
    plan["plan_id"]=digest({k:v for k,v in plan.items() if k!="plan_id"})

class EscalatingTests(unittest.TestCase):
    def setUp(self):
        manifest,self.tasks,self.cases,_=load_suite()
        self.plans={s:make_plan(manifest,self.tasks,provider="openai",model="fixture",task_ids=["repair_null","size","module_invoice"],
                    repeats=1,max_attempts=3,guide_style="selective",repair_style=s) for s in ("compact","focused","escalating")}
        self.plan=self.plans["escalating"]

    def trial(self,task="repair_null",language="evo"):
        return next(t for t in self.plan["trials"] if (t["task"],t["language"])==(task,language))

    def test_initial_and_python_control(self):
        for p in self.plans.values():
            validate_plan(p)
            self.assertEqual(p["prompts"],self.plan["prompts"])
        for t in self.plan["trials"]:
            self.assertEqual(repair_text(self.plan,t),render_prompt(self.tasks[t["task"]],t["language"],guide="selective" if t["language"]=="evo" else False))
            if t["language"]=="python":
                for prev in (prior({"main.py":"def solve(x):return 0"}),prior(None),prior(None,2),prior(None,1,"timeout")):
                    self.assertEqual(repair_text(self.plan,t,prev),repair_text(self.plans["compact"],t,prev))

    def test_dedup_and_unchanged_specification(self):
        t=self.trial();starter=self.tasks[t["task"]]["starter"]["evo"]
        ctx=self.plan["retry_contexts"][t["prompt_key"]]
        for n in (1,2):
            text=repair_text(self.plan,t,prior(starter,n))
            self.assertIn(self.tasks[t["task"]]["prompt"],text)
            self.assertEqual(starter_from_text(text),starter)
            self.assertTrue(text.endswith("previous source is the starter above. Return full JSON."))
            self.assertEqual(text.count(json.dumps(starter,ensure_ascii=False)),1)
        changed={"main.evo":"solve(x)=0"}
        for n in (1,2):
            text=repair_text(self.plan,t,prior(changed,n))
            self.assertIn(canonical(changed).decode(),text)
            self.assertEqual(starter_from_text(text),starter)
            self.assertTrue(text.startswith(ctx["lean" if n==1 else "broad"]["text"]))
        module=self.trial("module_invoice")
        files={"main.evo":"import helper as h\nsolve(x)=0","helper.evo":"work(x)=0"}
        self.assertIn(canonical(files).decode(),repair_text(self.plan,module,prior(files)))

    def test_escalation_and_frozen_render(self):
        t=self.trial("size");ctx=self.plan["retry_contexts"][t["prompt_key"]]
        candidate={"main.evo":"solve(x)=0"}
        with patch("evo_bench.selective.render",side_effect=AssertionError("guide read at retry time")),patch("evo_bench.runner.load_suite",side_effect=AssertionError("corpus read at retry time")):
            self.assertTrue(repair_text(self.plan,t,prior(candidate)).startswith(ctx["lean"]["text"]))
            for p in (prior(candidate,2),prior(candidate,3),prior(candidate,1,"timeout"),prior(None),prior(candidate,None)):
                self.assertTrue(repair_text(self.plan,t,p).startswith(ctx["broad"]["text"]))
        with self.assertRaises(ValueError):repair_text(self.plan,t,prior(candidate,1,"pass"))

    def test_context_hashes_and_starter_identity(self):
        t=self.trial();key=t["prompt_key"]
        p=copy.deepcopy(self.plan);p["retry_contexts"][key]["lean"]["text"]+="changed";rehash(p)
        with self.assertRaisesRegex(ValueError,"hash mismatch"):validate_plan(p)
        p=copy.deepcopy(self.plan);p["retry_contexts"][key]["starter_sha256"]="f"*64;rehash(p)
        with self.assertRaisesRegex(ValueError,"starter hash mismatch"):validate_plan(p)
        p=copy.deepcopy(self.plan);p["retry_contexts"].pop(key);rehash(p)
        with self.assertRaisesRegex(ValueError,"keys differ"):validate_plan(p)
        p=copy.deepcopy(self.plan);py=self.trial(language="python")["prompt_key"]
        p["retry_contexts"][py]["lean"]={"text":"changed","sha256":hashlib.sha256(b"changed").hexdigest()};rehash(p)
        with self.assertRaisesRegex(ValueError,"Python retry control"):validate_plan(p)

    def test_public_metadata_only(self):
        task=self.tasks["repair_null"]
        with patch("evo_bench.runner.load_suite",side_effect=AssertionError("must not inspect corpus")):
            a=freeze_escalating(task,"evo")
            b=freeze_escalating({**task,"id":"another","cases":"SECRET","reference":"UNKNOWN"},"evo")
        self.assertEqual(a,b)
        self.assertNotIn("SECRET",str(a))
        ambiguous={**task,"prompt":task["prompt"]+"\nRepair this starter:\n{}"}
        self.assertIsNone(freeze_escalating(ambiguous,"evo")["starter_sha256"])

    def test_mocked_campaign_resume(self):
        manifest,tasks,cases,_=load_suite()
        p=make_plan(manifest,tasks,provider="openai",model="fixture",languages=("evo",),task_ids=["repair_null"],repeats=1,max_attempts=3,repair_style="escalating")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"run";meta=campaign.init(root,p,IMAGE)
            starter=tasks["repair_null"]["starter"]["evo"]
            def send(req):
                return {"model":"fixture","status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":json.dumps(starter)}]}],"usage":{"input_tokens":10,"output_tokens":5}}
            for n in (1,2,3):
                step,_=campaign.state(root,campaign.metadata(root))
                self.assertEqual(step[2],n)
                req=campaign.request_for(p,step[1],step[3])
                if n>1:self.assertTrue(req["input"].startswith(p["retry_contexts"][step[1]["prompt_key"]]["lean" if n==2 else "broad"]["text"]))
                self.assertEqual(campaign.advance(root,meta,send=send)["state"],"received")
                grade={"task":"repair_null","language":"evo","image":IMAGE,"backend":"rootless-podman-experimental",
                       "source_sha256":digest(starter),"task_sha256":digest(tasks["repair_null"]),"case_set_sha256":digest(cases["repair_null"]),
                       "total":3,"passed":0,"cases":[{"verdict":"wrong_output"}]*3}
                campaign.import_grade(root,meta,grade)
            self.assertIsNone(campaign.state(root,meta)[0])
            summary=campaign.report(root,meta)["summary"]["total"]
            self.assertEqual(summary["repair_attempts"],2)
            self.assertEqual(summary["usage"]["input_tokens"]["known_sum"],30)

    def test_matched_comparator(self):
        with tempfile.TemporaryDirectory() as d:
            reports=[]
            for style,p in self.plans.items():
                root=Path(d)/style;meta=campaign.init(root,p,IMAGE);reports.append(campaign.report(root,meta))
            self.assertEqual(len(repair_compare.compare(reports)["arms"]),3)
            other=copy.deepcopy(reports[-1]);p=other["plan"]
            key=self.trial("size")["prompt_key"]
            t=p["retry_contexts"][key]["lean"];t["text"]+="changed";t["sha256"]=hashlib.sha256(t["text"].encode()).hexdigest()
            rehash(p);other["campaign_id"]=digest({"plan":p,"image":IMAGE})
            with self.assertRaisesRegex(ValueError,"Escalating context mismatch"):repair_compare.compare([reports[0],other])

    def test_token_measurement(self):
        try:import tiktoken
        except ImportError:self.skipTest("tiktoken optional")
        from evo_bench.feedback_bench import measure
        r=measure()
        for row in r["encodings"].values():
            self.assertLess(row["broken_starter_totals"]["evo"]["escalating"],row["broken_starter_totals"]["evo"]["focused"])
            self.assertLess(row["retry_totals"]["evo"]["escalating"],row["retry_totals"]["evo"]["focused"])
            self.assertEqual(row["retry_totals"]["python"]["escalating"],row["retry_totals"]["python"]["compact"])
            self.assertGreater(row["repeat_totals"]["evo"]["escalating"],row["retry_totals"]["evo"]["escalating"])

if __name__=="__main__":unittest.main()
