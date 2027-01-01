import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from evo_bench import isolated,model
from evo_bench.runner import load_suite
from evo_bench.trials import make_plan,summarize,digest

class IsolationTests(unittest.TestCase):
    def test_command(self):
        image="sha256:"+"a"*64
        args=isolated.command(["podman","--remote=false"],image,"unique")
        for flag in ("--network=none","--read-only","--cap-drop=ALL","--pull=never","--http-proxy=false","--env-host=false","--timeout=20","--memory=128m","--pids-limit=32","--log-driver=none","--security-opt=no-new-privileges"):
            self.assertIn(flag,args)
        self.assertNotIn("--privileged",args)
        self.assertFalse(any(x.startswith(("-v","--volume","--mount")) for x in args))
    def test_fail_closed(self):
        with patch.object(isolated.shutil,"which",return_value=None),patch.object(isolated.os,"geteuid",return_value=1000,create=True),patch.object(isolated.sys,"platform","linux"):
            with self.assertRaises(isolated.IsolationError):isolated.preflight("sha256:"+"a"*64)
        with self.assertRaises(isolated.IsolationError):isolated.preflight("latest")
    @unittest.skipUnless(sys.platform=="linux","Linux pipe selector")
    def test_bounded_io(self):
        def run(src,payload=b"",limit=128,timeout=2):
            return isolated.bounded_process([sys.executable,"-c",src],payload,limit=limit,timeout=timeout)
        self.assertEqual(run("import sys;print(len(sys.stdin.buffer.read()))",b"x"*100000),(0,b"100000\n",None))
        self.assertEqual(run("print('x'*100000)")[2],"output_limit")
        self.assertEqual(run("import sys;sys.stderr.write('x'*100000)")[2],"output_limit")
        self.assertEqual(run("import time;time.sleep(5)",b"x"*100000,timeout=.15)[2],"timeout")
    def test_external_grade(self):
        _,tasks,cases,refs=load_suite()
        with patch.object(isolated,"preflight",return_value=["fake"]),patch.object(isolated,"run_case",side_effect=[(0,b"0",None),(0,b"3",None),(0,b"1",None)]):
            r=isolated.evaluate(tasks["size"],cases["size"],"python",refs["size"]["python"],"sha256:"+"a"*64)
        self.assertEqual(r["passed"],3)
        with patch.object(isolated,"preflight",side_effect=isolated.IsolationError("unavailable")),patch.object(isolated,"run_case") as launch:
            with self.assertRaises(isolated.IsolationError):isolated.evaluate(tasks["size"],cases["size"],"python",refs["size"]["python"],"bad")
            launch.assert_not_called()

class ModelTests(unittest.TestCase):
    def setUp(self):
        manifest,tasks,_,_=load_suite()
        self.plan=make_plan(manifest,tasks,provider="openai",model="test-fixture",kind="model",max_attempts=1,repeats=1,task_ids=["size"])
        self.trial=next(t["id"] for t in self.plan["trials"] if t["language"]=="python")
        self.response={"id":"fixture","model":"test-fixture","status":"completed",
            "output":[{"type":"message","content":[{"type":"output_text","text":'{"main.py":"def solve(x):return len(x)"}'}]}],
            "usage":{"input_tokens":120,"output_tokens":30,"input_tokens_details":{"cached_tokens":0}}}
    def test_request(self):
        req=model.request_for(self.plan,self.trial)
        self.assertFalse(req["store"])
        self.assertIn("Return the number",req["input"])
        self.assertNotIn("def solve(x):return len(x)",req["input"])
        self.assertNotIn("tools",req)
    def test_flow(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"receipt.json";calls=[]
            def send(req):calls.append(req);return self.response
            receipt=model.generate(self.plan,self.trial,out,send=send)
            self.assertEqual(len(calls),1)
            with self.assertRaises(FileExistsError):model.generate(self.plan,self.trial,out,send=send)
            self.assertEqual(len(calls),1)
            candidate=model.validate_receipt(self.plan,receipt)["candidate"]
            grade={"task":"size","language":"python","backend":"rootless-podman-experimental","source_sha256":digest(candidate),
                   "cases":[{"verdict":"pass"}]*3,"passed":3,"total":3}
            r=model.ledger_record(self.plan,receipt,grade)
            self.assertEqual(r["verdict"],"pass")
            self.assertIsNone(r["usage"]["cost_microusd"])
            self.assertEqual(summarize(self.plan,[r])["total"]["first_pass"],1)
            grade["source_sha256"]="wrong"
            with self.assertRaises(ValueError):model.ledger_record(self.plan,receipt,grade)
    def test_invalid_candidate(self):
        self.response["output"][0]["content"][0]["text"]='{"main.py":"a","main.py":"b"}'
        self.assertEqual(model.parse_response(self.plan,self.trial,self.response)["candidate_status"],"invalid_candidate")
        self.response["output"][0]["content"][0]["text"]='{"../main.py":"a"}'
        self.assertEqual(model.parse_response(self.plan,self.trial,self.response)["candidate_status"],"invalid_candidate")
    def test_uncertain_call(self):
        with tempfile.TemporaryDirectory() as d:
            def send(req):raise RuntimeError("secret not to log")
            receipt=model.generate(self.plan,self.trial,Path(d)/"r.json",send=send)
            self.assertEqual(receipt["state"],"uncertain")
            self.assertNotIn("secret",str(receipt))
            with self.assertRaises(ValueError):model.validate_receipt(self.plan,receipt)

if __name__=="__main__":unittest.main()
