import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from evo_feedback import decode,encode,format_brief,format_packet
from evo_validate import validate
from evo_bench.feedback_bench import FAULTS
from evo_bench.runner import load_suite
from evo_bench.trials import make_plan,validate_plan,digest
from evo_bench import campaign
from evo_bench.repair_context import repair_text

class FeedbackTests(unittest.TestCase):
    def test_roundtrip(self):
        for label,source in FAULTS.items():
            with self.subTest(label=label):
                r=validate(source,data=True)
                self.assertEqual(decode(json.loads(format_packet(r))),r)
                self.assertEqual(r["ok"],format_brief(r)=="OK")
        for code,msg in [("P101","future message"),("P102","different"),("P103","new"),("S102","unknown"),("S101","Column 2: \"quoted\"\nline")]:
            r={"ok":False,"errors":[[None,code,msg]]}
            self.assertEqual(decode(encode(r)),r)
    def test_cli(self):
        root=Path(__file__).resolve().parent
        for flag in ("--brief","--packet"):
            p=subprocess.run([sys.executable,str(root/"evo.py"),"validate","-","--profile","data",flag],input='print open("x")',text=True,capture_output=True)
            self.assertEqual(p.returncode,1)
            if flag=="--packet":self.assertEqual(decode(json.loads(p.stdout)),validate('print open("x")',data=True))
            else:self.assertEqual(p.stdout.strip(),"1 P102: data: unavailable name 'open'")
    def test_invalid_packet(self):
        for rows in ({},[[0,"P101","imports"]],[[1,"P101","unknown"]],[[1,"S101","x",True]],[[1,"S101",1]]):
            with self.assertRaises(ValueError):decode(rows)

class RetryTests(unittest.TestCase):
    def setUp(self):
        m,t,_,_=load_suite()
        self.plans={s:make_plan(m,t,provider="openai",model="fixture",task_ids=["size"],repeats=1,max_attempts=2,repair_style=s) for s in ("legacy","compact","focused")}
        self.trial=next(t for t in self.plans["legacy"]["trials"] if t["language"]=="evo")
    def test_frozen_context(self):
        candidate={"main.evo":"solve(x)=0"}
        previous={"record":{"verdict":"fail"},"result":{"candidate":candidate}}
        baseline=repair_text(self.plans["legacy"],self.trial)
        for style,p in self.plans.items():
            validate_plan(p);self.assertEqual(repair_text(p,self.trial),baseline)
            retry=repair_text(p,self.trial,previous)
            self.assertIn('{"main.evo":"solve(x)=0"}',retry)
            self.assertIn("fail",retry)
        p=self.plans["focused"]
        self.assertIn(p["repair_prompts"]["size/evo"]["text"],repair_text(p,self.trial,previous))
        self.assertLess(len(repair_text(p,self.trial,previous)),len(repair_text(self.plans["legacy"],self.trial,previous)))
    def test_tampered_alternate(self):
        import copy
        p=copy.deepcopy(self.plans["focused"]);p["repair_prompts"]["size/evo"]["text"]+="changed"
        p["plan_id"]=digest({k:v for k,v in p.items() if k!="plan_id"})
        with self.assertRaises(ValueError):validate_plan(p)
    def test_legacy_plan(self):
        p=self.plans["legacy"].copy();p.pop("repair_style");p["plan_id"]=digest({k:v for k,v in p.items() if k!="plan_id"})
        validate_plan(p)
        prior={"record":{"verdict":"fail"},"result":{"candidate":None}}
        self.assertEqual(repair_text(p,self.trial,prior),repair_text(self.plans["legacy"],self.trial,prior))
    def test_matched_comparison(self):
        from evo_bench.repair_compare import compare
        with tempfile.TemporaryDirectory() as d:
            reports=[]
            for style,p in self.plans.items():
                root=Path(d)/style;meta=campaign.init(root,p,"sha256:"+"a"*64)
                reports.append(campaign.report(root,meta))
            r=compare(reports)
            self.assertEqual(len(r["arms"]),3)
            self.assertEqual(r["comparisons"][0]["paired_final"]["evo"]["pending"],1)
            with self.assertRaises(ValueError):compare([reports[0],reports[0]])
    def test_focused_resume(self):
        p=self.plans["focused"]
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"run";meta=campaign.init(root,p,"sha256:"+"a"*64)
            def send(req):return {"model":"fixture","status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":"invalid"}]}],"usage":{"input_tokens":10,"output_tokens":5}}
            campaign.advance(root,meta,send=send)
            step,records=campaign.state(root,meta)
            self.assertEqual(step[2],2)
            request=campaign.request_for(p,step[1],step[3])
            self.assertTrue(request["input"].endswith("Retry: invalid file map. Return complete JSON."))
            campaign.advance(root,meta,send=send)
            self.assertEqual(campaign.state(root,meta)[1][1]["attempt"],2)
if __name__=="__main__":unittest.main()
