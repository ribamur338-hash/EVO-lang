import itertools
import json
import random
import statistics
import subprocess
import sys
import tempfile
import unittest
from collections import deque
from pathlib import Path
import evo_runtime as rt
from test_evo_019 import run

class Algorithms(unittest.TestCase):
    def test_apply(self):
        calls=[]
        def f(*args):calls.append(args);return sum(args)
        self.assertEqual(rt.apply(f,[2,3]),5)
        self.assertEqual(rt.apply(f,[]),0)
        self.assertEqual(calls,[(2,3),()])
        with self.assertRaises(ZeroDivisionError):rt.apply(lambda x:1/x,[0])
    def test_rotate(self):
        for n in range(10):
            x=list(range(n))
            for k in range(-20,21):
                expected=deque(x);expected.rotate(-k)
                y=rt.rotate(x,k)
                self.assertEqual(y,list(expected));self.assertIsNot(y,x)
            self.assertEqual(x,list(range(n)))
        self.assertEqual(rt.rotate("é💡a",-1),"aé💡")
        self.assertEqual(rt.rotate([],10**100),[])
    def test_runs(self):
        calls=[]
        def f(a,b):calls.append((a,b));return a<b
        self.assertEqual(rt.runs([1,3,2,2,4],f),[[1,3],[2],[2,4]])
        self.assertEqual(calls,[(1,3),(3,2),(2,2),(2,4)])
        self.assertEqual(rt.runs([],f),[])
        for x in itertools.product(range(3),repeat=5):
            self.assertEqual(rt.runs(x,lambda a,b:a==b),[list(g) for _,g in itertools.groupby(x)])
    def test_numeric(self):
        rng=random.Random(24)
        for n in range(1,30):
            a=[rng.randint(-100,100) for _ in range(n)]
            b=[rng.randint(-100,100) for _ in range(n)]
            self.assertEqual(rt.median(a),statistics.median(a))
            self.assertIs(type(rt.median(a)),float)
            self.assertEqual(rt.dist2(a,b),sum((x-y)**2 for x,y in zip(a,b)))
        self.assertEqual(rt.dist2([10**100],[0]),10**200)
        self.assertEqual(rt.dist2([],[]),0)
        self.assertEqual(rt.dist2([1.5,2],[0.5,-1]),10.0)
        self.assertEqual(rt.median([1e308,1e308]),1e308)
        self.assertEqual(rt.median([-1e308,1e308]),0.0)
    def test_invalid(self):
        for fn,args in [(rt.apply,(1,[])),(rt.apply,(sum,1)),(rt.rotate,([],True)),
                        (rt.rotate,(1,2)),(rt.runs,([],1)),(rt.median,([],)),
                        (rt.median,([True],)),(rt.median,([float("nan")],)),
                        (rt.dist2,([1],[])),(rt.dist2,([False],[0])),
                        (rt.dist2,([float("inf")],[0])),(rt.occurs,("a",1))]:
            with self.subTest(fn=fn.__name__),self.assertRaises(rt.EvoError):fn(*args)
    def test_occurs(self):
        for x,y in [("aaaa","aa"),("abc",""),("",""),("é💡é","é"),("abc","z")]:
            self.assertEqual(rt.occurs(x,y),x.count(y))
    def test_profiles_and_standalone(self):
        source='print json.stringify([apply(pow,[2,10,7]),rotate([1,2,3],-1),runs([1,2,1],(a,b)=>a<b),median([1,4]),dist2([0,0],[3,4]),occurs("aaaa","aa")])'
        expected=[2,[3,1,2],[[1,2],[1]],2.5,25,2]
        for profile in (None,"data"):
            self.assertEqual(json.loads(run(source,profile)),expected)
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"f.evo";out=Path(d)/"f.py";src.write_text(source)
            subprocess.run([sys.executable,"evo.py","compile",str(src),"-o",str(out)],check=True,capture_output=True)
            result=subprocess.run([sys.executable,"-I",str(out)],check=True,capture_output=True,text=True)
            self.assertEqual(json.loads(result.stdout),expected)
    def test_compact_algorithms(self):
        from evo_bench.runner import load_suite
        _,_,_,refs=load_suite()
        src=refs["max_subarray"]["evo"]["main.evo"]
        for x in itertools.product(range(-2,3),repeat=3):
            expected=max(sum(x[i:j]) for i in range(len(x)) for j in range(i+1,len(x)+1))
            self.assertEqual(int(run(src+'\nprint solve('+str(list(x))+')')),expected)

if __name__=="__main__":unittest.main()
