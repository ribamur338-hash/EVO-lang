import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from evo_bench import campaign,ollama,model_compare
from evo_bench.runner import load_suite
from evo_bench.trials import make_plan,digest

IMAGE="sha256:"+"a"*64
MODEL_DIGEST="b"*64

class CampaignTests(unittest.TestCase):
    def setUp(self):
        manifest,self.tasks,self.cases,_=load_suite()
        self.plan=make_plan(manifest,self.tasks,provider="ollama",model="fixture:1",kind="synthetic",max_attempts=2,
                            task_ids=["size"],repeats=1,settings={"model_digest":MODEL_DIGEST,"num_ctx":8192})
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"run";self.meta=campaign.init(self.root,self.plan,IMAGE)
    def send(self,good=True):
        # Capture before the receipt reservation changes state to uncertain.
        trial=campaign.state(self.root,self.meta)[0][1]
        import json
        files={"main.evo":"solve(x)=x.len"} if trial["language"]=="evo" else {"main.py":"def solve(x):return len(x)"}
        return campaign.advance(self.root,self.meta,send=lambda req:{"model":"fixture:1","done":True,"done_reason":"stop",
              "response":json.dumps(files) if good else "bad","prompt_eval_count":120,"eval_count":20})
    def grade(self,passed=True):
        _,trial,n,result=campaign.state(self.root,self.meta)[0];tid=trial["task"]
        return {"task":tid,"language":trial["language"],"image":IMAGE,"backend":"rootless-podman-experimental",
                "source_sha256":digest(result["candidate"]),"task_sha256":digest(self.tasks[tid]),"case_set_sha256":digest(self.cases[tid]),
                "total":3,"passed":3 if passed else 0,"cases":[{"verdict":"pass" if passed else "wrong_output"}]*3}
    def test_repair_and_resume(self):
        self.send();bad=self.grade(False)
        with self.assertRaises(ValueError):campaign.import_grade(self.root,self.meta,dict(bad,image="bad"))
        campaign.import_grade(self.root,self.meta,bad)
        step,records=campaign.state(self.root,campaign.metadata(self.root))
        self.assertEqual(step[2],2);self.assertFalse(records[0]["final"])
        req=campaign.request_for(self.plan,step[1],step[3])
        self.assertIn("Previous source",req["prompt"]);self.assertNotIn("expected",req["prompt"])
        self.send();campaign.import_grade(self.root,self.meta,self.grade())
        self.send(False);self.send();campaign.import_grade(self.root,self.meta,self.grade())
        step,records=campaign.state(self.root,self.meta)
        self.assertIsNone(step);self.assertEqual(len(records),4)
        summary=campaign.report(self.root,self.meta)["summary"]["total"]
        self.assertEqual((summary["first_pass"],summary["final_pass"],summary["repair_attempts"]),(0,2,2))
        self.assertEqual(summary["usage"]["output_tokens"]["total_for_all_scheduled_trials"],80)
    def test_uncertain_stops(self):
        def fail(req):raise RuntimeError("private")
        r=campaign.advance(self.root,self.meta,send=fail)
        self.assertEqual(r["state"],"uncertain");self.assertNotIn("private",str(r))
        self.assertEqual(campaign.state(self.root,self.meta)[0][0],"uncertain")
        with self.assertRaises(ValueError):campaign.advance(self.root,self.meta,send=fail)
    def test_comparison(self):
        report=campaign.report(self.root,self.meta)
        from copy import deepcopy
        other=deepcopy(report);plan=other["plan"];plan["model"]="fixture:2"
        plan["plan_id"]=digest({k:v for k,v in plan.items() if k!="plan_id"})
        other["campaign_id"]=digest({"plan":plan,"image":IMAGE})
        from evo_bench.trials import summarize
        other["summary"]=summarize(plan,[])
        result=model_compare.compare([report,other])
        self.assertEqual(result["models"][0]["paired_final"]["pending"],1)
        with self.assertRaises(ValueError):model_compare.compare([report,report])
        other["image"]="bad"
        with self.assertRaises(ValueError):model_compare.compare([report,other])
    def test_no_live_synthetic(self):
        with self.assertRaises(ValueError):campaign.advance(self.root,self.meta)
    def test_openai_campaign(self):
        manifest,tasks,_,_=load_suite()
        plan=make_plan(manifest,tasks,provider="openai",model="fixture",kind="synthetic",max_attempts=2,task_ids=["size"],repeats=1)
        root=Path(self.tmp.name)/"openai";meta=campaign.init(root,plan,IMAGE)
        def response(req):
            self.assertFalse(req["store"])
            return {"model":"fixture","status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":"invalid"}]}],"usage":{"input_tokens":10,"output_tokens":5}}
        receipt=campaign.advance(root,meta,send=response)
        self.assertEqual(receipt["state"],"received")
        step,records=campaign.state(root,meta)
        self.assertEqual(step[2],2)
        self.assertIn("did not contain a valid",campaign.request_for(plan,step[1],step[3])["input"])
        self.assertFalse(records[0]["final"])
    def test_ollama_transport(self):
        calls=[]
        def local(method,path,data=None):
            calls.append((method,path))
            if method=="GET":return {"models":[{"name":"fixture:1","digest":MODEL_DIGEST}]}
            return {"model":"fixture:1","done":True}
        req=ollama.request_for(self.plan,"test")
        self.assertEqual(req["options"]["num_predict"],self.plan["max_output_tokens"])
        ollama.generate(self.plan,req,local)
        self.assertEqual(calls,[("GET","/api/tags"),("POST","/api/generate"),("GET","/api/tags")])
        with self.assertRaises(ValueError):ollama.verify_model(self.plan,lambda *a:{"models":[]})
        with self.assertRaises(ValueError):ollama.verify_model(self.plan,lambda *a:{"models":[{"name":"fixture:1","digest":MODEL_DIGEST,"remote_host":"remote"}]})

if __name__=="__main__":unittest.main()
