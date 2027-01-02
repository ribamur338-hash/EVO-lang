"""Exact streaming arithmetic and fail-closed evaluator contracts."""
import json
import random
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch
import evo_runtime as rt
from evo_bench import isolated,readiness
from evo_bench.isolation.worker import parse_request
from evo_bench.runner import load_suite

def reference_stats(xs):
    n=len(xs);total=sum(Fraction(x) for x in xs)
    has_float=any(type(x) is float for x in xs)
    return dict(count=n,sum=float(total) if has_float else int(total),min=min(xs) if xs else None,max=max(xs) if xs else None,mean=float(total/n) if n else None)

class ExactAndEvidenceTests(unittest.TestCase):
    def assertExact(self,actual,expected):
        self.assertIs(type(actual),type(expected))
        self.assertEqual(actual,expected)
        if isinstance(expected,dict):
            for k,v in expected.items():self.assertExact(actual[k],v)
    def test_numeric(self):
        rng=random.Random(32)
        values=[-7,0,3,2**100,-2**100,0.1,-0.5,2**-1074,-2**-1074,1e100,-1e100,2.0]
        for _ in range(250):
            a=rng.choices(values,k=rng.randrange(30));b=rng.choices(values,k=len(a))
            self.assertExact(rt._evo_stats(iter(a)),reference_stats(a))
            total=sum((Fraction(x)-Fraction(y))**2 for x,y in zip(a,b))
            want=float(total) if any(type(x) is float for x in a+b) else int(total)
            self.assertExact(rt.dist2(a,b),want)
        self.assertExact(rt._evo_stats([1e308,-1e308,1]),{"count":3,"sum":1.0,"min":-1e308,"max":1e308,"mean":1/3})
        self.assertExact(rt.dist2([1e308],[1e308]),0.0)
        self.assertExact(rt.dist2([2**100],[0]),2**200)
        with self.assertRaises(OverflowError):rt._evo_stats([1e308,1e308])
        with self.assertRaises(OverflowError):rt.dist2([1e308],[0])
        for bad in (True,float("inf"),float("nan"),"1"):
            with self.assertRaises(rt.EvoError):rt._evo_stats([bad])
            with self.assertRaises(rt.EvoError):rt.dist2([bad],[0])

    def test_strict_output_and_request(self):
        good=b'{"a":[1,2.5]}'
        self.assertEqual(isolated.strict_json(good),{"a":[1,2.5]})
        for raw in (b'{"a":1,"a":2}',b'{"a":{"b":1,"b":2}}',b'NaN',b'1e1000',b'\xff',b'1 2'):
            with self.assertRaises(ValueError):isolated.strict_json(raw)
        raw=b'{"language":"python","files":{"main.py":"pass"}}'
        self.assertEqual(parse_request(raw),("python","main.py",{"main.py":"pass"}))
        for bad in (raw+b" "*(isolated.MAX_REQUEST+1),b'{"language":"python","language":"evo","files":{"main.evo":"print 1"}}',
                    b'{"language":"python","files":{"../main.py":"pass"}}',b'{"language":"python","files":{"main.py":1}}',
                    b'{"language":"python","files":{"main.py":"pass"},"extra":1}',b'[]'):
            with self.assertRaises(ValueError):parse_request(bad)

    @unittest.skipUnless(sys.platform=="linux","Linux pipe selector/process groups")
    def test_bounds_and_cleanup(self):
        def run(src,**kw):return isolated.bounded_process([sys.executable,"-c",src],b"",**kw)
        self.assertEqual(run("print('x'*127,end='')",limit=128),(0,b"x"*127,None))
        r=run("print('x'*128,end='')",limit=128)
        self.assertEqual(r[2],"output_limit");self.assertLessEqual(len(r[1]),128)
        r=run("import sys;sys.stdout.write('a'*70);sys.stdout.flush();sys.stderr.write('b'*70)",limit=128)
        self.assertEqual(r[2],"output_limit");self.assertLessEqual(len(r[1]),128)
        with patch.object(isolated.os,"killpg",wraps=isolated.os.killpg) as kill:
            r=run("import time;time.sleep(5)",timeout=.15)
            self.assertEqual(r[2],"timeout");kill.assert_called_once()
        for kwargs in ({"limit":0},{"timeout":True},{"timeout":float("inf")}):
            with self.assertRaises(ValueError):run("pass",**kwargs)
        with self.assertRaises(ValueError):isolated.bounded_process([sys.executable,"-c","pass"],b"x"*(isolated.MAX_REQUEST+1))

    def test_strict_grade(self):
        _,tasks,cases,refs=load_suite()
        image="sha256:"+"a"*64
        with patch.object(isolated,"preflight",return_value=["fake"]),patch.object(isolated,"run_case",side_effect=[(0,b'{"a":1,"a":2}',None),(0,b'1e1000',None),(0,b"1",None)]):
            result=isolated.evaluate(tasks["size"],cases["size"],"python",refs["size"]["python"],image)
        self.assertEqual([x["verdict"] for x in result["cases"]],["invalid_json","invalid_json","pass"])

    def test_evidence(self):
        image="sha256:"+"b"*64
        fingerprint=readiness.policy_fingerprint()
        smoke={"kind":"external_isolation_smoke_not_audit","image":image,"policy_sha256":fingerprint,
               "checks":dict.fromkeys(readiness.SMOKE_CHECKS,True),"passed":True}
        review=readiness.template(image)
        review["reviewer"]="synthetic fixture only"
        for v in review["checks"].values():v.update(passed=True,evidence="mock evidence")
        with patch.object(readiness.shutil,"which",return_value="/fake/podman"),patch.object(readiness.os,"geteuid",return_value=1000,create=True),patch.object(readiness.sys,"platform","linux"):
            self.assertTrue(readiness.assess(image,smoke,review)["ready_for_reviewed_pilot"])
            for bad in ({**smoke,"image":"wrong"},{**smoke,"policy_sha256":"wrong"},{**smoke,"passed":1},{**smoke,"checks":{}}):
                self.assertFalse(readiness.assess(image,bad,review)["ready_for_reviewed_pilot"])
            self.assertFalse(readiness.assess(image,smoke,readiness.template(image))["ready_for_reviewed_pilot"])
            self.assertFalse(readiness.assess(image,smoke,{**review,"reviewer":""})["ready_for_reviewed_pilot"])
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/"smoke.json";b=root/"review.json";c=root/"candidate.json"
            a.write_text("{}");b.write_text("{}");c.write_text('{"main.py":"pass"}')
            args=["isolated","size","python",str(c),"--image",image,"--reviewed-isolation","--smoke-report",str(a),"--review-report",str(b),"--out",str(root/"grade.json")]
            with patch.object(sys,"argv",args),patch.object(isolated,"evaluate") as launch:
                self.assertEqual(isolated.main(),2);launch.assert_not_called()
            self.assertFalse((root/"grade.json").exists())
            a.write_bytes(b" "* (readiness.MAX_REPORT+1))
            with self.assertRaises(ValueError):readiness.read_report(a)

    def test_reviewed_cli_binds_evidence(self):
        # Mock only: no container is launched and no report is an attestation.
        from evo_bench.trials import digest
        image="sha256:"+"c"*64
        smoke={"kind":"external_isolation_smoke_not_audit","image":image,"policy_sha256":readiness.policy_fingerprint(),
               "checks":dict.fromkeys(readiness.SMOKE_CHECKS,True),"passed":True}
        review=readiness.template(image);review["reviewer"]="synthetic"
        for v in review["checks"].values():v.update(passed=True,evidence="mock")
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);a=root/"smoke.json";b=root/"review.json";c=root/"candidate.json";out=root/"grade.json"
            a.write_text(json.dumps(smoke));b.write_text(json.dumps(review));c.write_text('{"main.py":"def solve(x):return len(x)"}')
            args=["isolated","size","python",str(c),"--image",image,"--reviewed-isolation","--smoke-report",str(a),"--review-report",str(b),"--out",str(out)]
            with patch.object(sys,"argv",args),patch.object(readiness.shutil,"which",return_value="/fake/podman"),patch.object(readiness.os,"geteuid",return_value=1000,create=True),patch.object(readiness.sys,"platform","linux"),patch.object(isolated,"evaluate",return_value={"passed":3,"total":3}) as grade:
                self.assertEqual(isolated.main(),0);grade.assert_called_once()
            self.assertEqual(json.loads(out.read_text())["readiness"],{"policy_sha256":smoke["policy_sha256"],"smoke_sha256":digest(smoke),"review_sha256":digest(review)})

    def test_metadata_preflight_refusal(self):
        image="sha256:"+"a"*64
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"containers").mkdir();(root/"containers"/"mounts.conf").write_text("# empty\n")
            info={"host":{"security":{"rootless":True,"seccompEnabled":True},"cgroupVersion":"v2","cgroupControllers":["cpu","memory","pids"]}}
            with patch.dict(isolated.os.environ,{"XDG_CONFIG_HOME":str(root)}),patch.object(isolated.shutil,"which",return_value="/fake/podman"),patch.object(isolated.sys,"platform","linux"),patch.object(isolated.os,"geteuid",return_value=1000,create=True):
                with patch.object(isolated,"bounded_process",side_effect=[(0,json.dumps(info).encode(),None),(0,json.dumps([{"Id":image}]).encode(),None)]):
                    self.assertEqual(isolated.preflight(image),["/fake/podman","--remote=false"])
                for result in ((0,b"{}",None),(0,b'{"host":1,"host":2}',None),(0,b"", "output_limit")):
                    with patch.object(isolated,"bounded_process",return_value=result),self.assertRaises(isolated.IsolationError):isolated.preflight(image)

if __name__=="__main__":unittest.main()
