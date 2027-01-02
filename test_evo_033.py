"""Numeric optimizations: exact oracle, single-pass and boundary contracts."""
import math
import random
import unittest
from fractions import Fraction
import evo_runtime as rt
from benchmark_numeric_033 import old_stats,old_base

class NumericTests(unittest.TestCase):
    def test_stats_oracle(self):
        r=random.Random(33)
        pool=[0,1,-1,2**100,-2**100,0.1,-0.5,2**-1074,-2**-1074,1e100,-1e100,-0.0]
        for _ in range(250):
            a=r.choices(pool,k=r.randrange(100))
            result=rt._evo_stats(iter(a));want=old_stats(a)
            self.assertEqual(result,want)
            for k in want:self.assertIs(type(result[k]),type(want[k]))
        self.assertEqual(rt._evo_stats([-0.0,0])["min"].hex(),"-0x0.0p+0")
    def test_product_oracle(self):
        r=random.Random(33)
        for size in (0,1,63,64,65,127,128,129,257,513):
            for pool in ([1,-2,3,7,2**100],[1.0,-0.5,2,2**-1074,1e100,1e-100],[0.0,3,-7,0.5]):
                xs=r.choices(pool,k=size)
                exact=math.prod(map(Fraction,xs))
                if any(type(x) is float for x in xs):
                    try:expected=float(exact)
                    except OverflowError:
                        with self.assertRaises(OverflowError):rt.prod(iter(xs))
                        continue
                else:expected=int(exact)
                got=rt.prod(iter(xs))
                self.assertIs(type(got),type(expected));self.assertEqual(got,expected)
                if type(got) is float:self.assertEqual(got.hex(),expected.hex())
        self.assertEqual(rt.prod([2,.5]*1000),1.0)
        self.assertEqual(rt.prod([2**1000,0,1.0]),0.0)
        self.assertEqual(rt.prod([-2**-1074,0.5]).hex(),"-0x0.0p+0")
        for bad in (True,None,"2",float("inf"),float("nan")):
            with self.assertRaises(rt.EvoError):rt.prod(iter([0,bad]))
            with self.assertRaises(rt.EvoError):rt._evo_stats(iter([0,bad]))
    def test_single_pass(self):
        seen=[]
        def stream():
            for n in range(130):
                seen.append(n);yield n
        self.assertEqual(rt.prod(stream()),0);self.assertEqual(seen,list(range(130)))
        seen.clear()
        self.assertEqual(rt._evo_stats(stream())["sum"],sum(range(130)))
        self.assertEqual(seen,list(range(130)))
    def test_base(self):
        r=random.Random(33)
        for n in (0,1,-1,2**3000,-2**3000,*[r.getrandbits(256) for _ in range(12)]):
            for radix in range(2,37):
                self.assertEqual(rt.base(n,radix),old_base(n,radix))
                self.assertEqual(int(rt.base(n,radix),radix),n)
        for a,b in ((True,2),(1,True),(1,1),(1,37)):
            with self.assertRaises(rt.EvoError):rt.base(a,b)


class HeldoutTests(unittest.TestCase):
    def test_freeze_and_prompt_no_case_leak(self):
        import json
        import tempfile
        from pathlib import Path
        from evo_bench import heldout
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            tasks=[{"id":"private_fixture","category":"math","mode":"function","prompt":"Return x."}]
            rows=[{"input":"secret"+str(i),"expected":"secret"+str(i)} for i in range(3)]
            (root/"tasks.json").write_text(json.dumps(tasks))
            (root/"cases.json").write_text(json.dumps({"private_fixture":rows}))
            m=heldout.freeze(root,"synthetic test reviewer")
            self.assertEqual(m["cases"],3)
            for lang in ("evo","python"):
                result=heldout.prompt(root,"private_fixture",lang)
                self.assertIn("Return x.",result)
                for secret in ("secret0","secret1","secret2",m["sha256"]["cases.json"],m["reviewer"]):
                    self.assertNotIn(secret,result)
            with self.assertRaises(FileExistsError):heldout.freeze(root,"different")
            rows[0]["expected"]="modified"
            (root/"cases.json").write_text(json.dumps({"private_fixture":rows}))
            with self.assertRaises(ValueError):heldout.load(root)
    def test_rejects_bad_schema(self):
        from evo_bench.heldout import validate
        task={"id":"private_fixture","category":"math","mode":"function","prompt":"Return x."}
        rows=[{"input":i,"expected":i} for i in range(3)]
        for t,c in (([dict(task,expected=0)],{"private_fixture":rows}),
                    ([dict(task,id="size")],{"size":rows}),([task],{"private_fixture":[]}),
                    ([task],{"private_fixture":[rows[0]]*3})):
            with self.assertRaises(ValueError):validate(t,c)
    def test_isolated_private_mode_mock(self):
        import json
        import sys
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from evo_bench import heldout,isolated,readiness
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);task={"id":"private_fixture","category":"math","mode":"function","prompt":"Return x."}
            rows=[{"input":i,"expected":i} for i in range(3)]
            (root/"tasks.json").write_text(json.dumps([task]))
            (root/"cases.json").write_text(json.dumps({"private_fixture":rows}))
            heldout.freeze(root,"synthetic reviewer")
            image="sha256:"+"d"*64
            fingerprint=readiness.policy_fingerprint()
            smoke={"kind":"external_isolation_smoke_not_audit","image":image,"policy_sha256":fingerprint,
                   "checks":dict.fromkeys(readiness.SMOKE_CHECKS,True),"passed":True}
            review=readiness.template(image);review["reviewer"]="synthetic"
            for v in review["checks"].values():v.update(passed=True,evidence="mock")
            (root/"smoke.json").write_text(json.dumps(smoke));(root/"review.json").write_text(json.dumps(review))
            (root/"candidate.json").write_text(json.dumps({"main.py":"def solve(x):return x"}))
            grade=root/"grade.json"
            args=["isolated","private_fixture","python",str(root/"candidate.json"),"--heldout",str(root),
                  "--image",image,"--reviewed-isolation","--smoke-report",str(root/"smoke.json"),
                  "--review-report",str(root/"review.json"),"--out",str(grade)]
            with patch.object(sys,"argv",args),patch.object(readiness.shutil,"which",return_value=None),patch.object(isolated,"evaluate") as launch:
                self.assertEqual(isolated.main(),2);launch.assert_not_called()
            self.assertFalse(grade.exists())
            with patch.object(sys,"argv",args),patch.object(readiness.shutil,"which",return_value="/fake/podman"),patch.object(readiness.os,"geteuid",return_value=1000,create=True),patch.object(readiness.sys,"platform","linux"),patch.object(isolated,"evaluate",return_value={"passed":3,"total":3}) as launch:
                self.assertEqual(isolated.main(),0)
                self.assertEqual(launch.call_args.args[:2],(task,rows))
            self.assertEqual(json.loads(grade.read_text())["split"],"private_heldout_caller_supplied_not_independently_verified")
            if sys.platform=="linux":self.assertEqual(grade.stat().st_mode&0o777,0o600)

if __name__=="__main__":unittest.main()
