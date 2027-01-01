import contextlib
import io
import json
import math
import tempfile
import subprocess
import sys
import unittest
from pathlib import Path
import evo
import evo_runtime as rt
from evo_bench.runner import load_suite
from evo_bench.trials import make_plan,summarize,validate_plan

def run(src,profile=None):
    with contextlib.redirect_stdout(io.StringIO()) as out:evo.run(src,profile=profile)
    return out.getvalue()

class UtilityTests(unittest.TestCase):
    def test_integer_utilities(self):
        for a,b in [(0,0),(-12,18),(9,-6),(0,7),(123,17)]:
            self.assertEqual(rt.gcd(a,b),math.gcd(a,b))
            self.assertEqual(rt.lcm(a,b),math.lcm(a,b))
        for n in range(12):self.assertEqual(rt.factorial(n),math.factorial(n))
        for fn,args in [(rt.gcd,(True,1)),(rt.lcm,(1.0,2)),(rt.factorial,(-1,)),(rt.isprime,(False,)),(rt.primes,(-1,)),(rt.base,(1,1)),(rt.base,(1,37)),(rt.base,(True,2))]:
            with self.subTest(fn=fn.__name__),self.assertRaises(rt.EvoError):fn(*args)
    def test_primes(self):
        def brute(n):return n>=2 and all(n%d for d in range(2,n))
        for n in range(-5,250):
            self.assertEqual(rt.isprime(n),brute(n))
            if n>=0:self.assertEqual(rt.primes(n),[x for x in range(n) if brute(x)])
        self.assertEqual(rt.primes(3),[2])
    def test_base_roundtrip(self):
        for radix in range(2,37):
            for value in (0,-1,1,-127,1234567890123456789):
                self.assertEqual(int(rt.base(value,radix),radix),value)
        self.assertEqual(rt.base(255,16),"ff")
    def test_reverse_scan(self):
        x=[1,2,3]
        self.assertEqual(rt.reverse(x),[3,2,1])
        self.assertEqual(x,[1,2,3])
        self.assertEqual(rt.reverse("é💡"),"💡é")
        calls=[]
        def accumulate(a,v):calls.append(v);return a+v
        self.assertEqual(rt.scan(x,0,accumulate),[1,3,6])
        self.assertEqual(calls,x)
        self.assertEqual(rt.scan([],10,accumulate),[])
        with self.assertRaises(rt.EvoError):rt.scan([],0,1)
        with self.assertRaises(rt.EvoError):rt.reverse(1)
    def test_evo_profile_and_shadow(self):
        src='print json.stringify([gcd(-6,9),lcm(4,6),factorial(5),isprime(17),primes(10),base(-31,16),reverse("ab"),scan([1,2,3],0,(a,x)=>a+x)])'
        for profile in (None,"data"):
            self.assertEqual(json.loads(run(src,profile)),[3,12,120,True,[2,3,5,7],"-1f","ba",[1,3,6]])
        self.assertEqual(run("gcd(x,y)=42\nprint gcd(1,2)"),"42\n")
    def test_standalone(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"f.evo";out=Path(d)/"f.py";src.write_text("print primes(10)")
            root=Path(__file__).resolve().parent
            subprocess.run([sys.executable,str(root/"evo.py"),"compile",str(src),"-o",str(out)],check=True,capture_output=True)
            result=subprocess.run([sys.executable,"-I",str(out)],check=True,capture_output=True,text=True)
            self.assertEqual(result.stdout,"[2, 3, 5, 7]\n")

class LedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        manifest,tasks,_,_=load_suite()
        cls.plan=make_plan(manifest,tasks,provider="fixture",model="dummy",task_ids=["size"],repeats=1,max_attempts=3)
    def record(self,id,attempt=1,verdict="pass",final=True,usage=None):
        return dict(plan_id=self.plan["plan_id"],trial_id=id,attempt=attempt,verdict=verdict,final=final,usage=usage)
    def test_frozen_plan(self):
        result=validate_plan(self.plan)
        self.assertEqual(len(result),2)
        tamper=json.loads(json.dumps(self.plan));tamper["model"]="other"
        with self.assertRaisesRegex(ValueError,"hash mismatch"):validate_plan(tamper)
        self.assertNotIn("expected",self.plan["prompts"]["size/python"]["text"])
    def test_missing_and_pending(self):
        id=self.plan["trials"][0]["id"]
        result=summarize(self.plan,[self.record(id)])
        total=result["total"]
        self.assertEqual((total["scheduled"],total["completed"],total["pending"],total["final_pass"]),(2,1,1,1))
        self.assertEqual(total["usage"]["input_tokens"]["missing_attempts"],1)
        self.assertIsNone(total["usage"]["input_tokens"]["known_sum"])
        self.assertIsNone(total["usage"]["input_tokens"]["total_for_all_scheduled_trials"])
    def test_repair_and_cost(self):
        a,b=[t["id"] for t in self.plan["trials"]]
        records=[self.record(a,1,"fail",False,{"input_tokens":10,"output_tokens":5,"cost_microusd":4}),
                 self.record(a,2,usage={"input_tokens":20,"output_tokens":6,"cost_microusd":7}),
                 self.record(b,usage={"input_tokens":0,"output_tokens":1,"cost_microusd":0})]
        r=summarize(self.plan,records)["total"]
        self.assertEqual((r["first_pass"],r["final_pass"],r["repair_attempts"]),(1,2,1))
        self.assertEqual(r["usage"]["input_tokens"]["total_for_all_scheduled_trials"],30)
        self.assertEqual(r["usage"]["cost_microusd"]["total_for_all_scheduled_trials"],11)
        self.assertIsNone(r["usage"]["cached_input_tokens"]["total_for_all_scheduled_trials"])
    def test_invalid_records(self):
        a=self.plan["trials"][0]["id"]
        cases=[[dict(self.record(a),plan_id="other")],[self.record("unknown")],[self.record(a,2)],[self.record(a),self.record(a,2)],
               [self.record(a,verdict="pass",final=False)],[self.record(a,usage={"input_tokens":True})],
               [self.record(a,usage={"input_tokens":1,"cached_input_tokens":2})]]
        for rows in cases:
            with self.subTest(rows=rows),self.assertRaises(ValueError):summarize(self.plan,rows)
    def test_no_attempts(self):
        r=summarize(self.plan,[])["total"]
        self.assertEqual(r["pending"],2)
        self.assertIsNone(r["usage"]["input_tokens"]["known_sum"])

if __name__=="__main__":unittest.main()
