"""Exact matrix and search regressions, including standalone/profile behavior."""
import bisect
import json
import random
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
import evo_runtime as rt
from test_evo_019 import run

def exact_dot(a,b):
    total=sum(Fraction(x)*Fraction(y) for x,y in zip(a,b))
    return float(total) if any(type(x) is float for x in (*a,*b)) else int(total)

class SearchMatrixTests(unittest.TestCase):
    def assertExact(self,actual,expected):
        self.assertIs(type(actual),type(expected))
        self.assertEqual(actual,expected)
        if isinstance(expected,list):
            for a,b in zip(actual,expected):self.assertExact(a,b)

    def test_exact_matrix(self):
        rng=random.Random(28)
        values=[-7,0,3,2**90,0.1,-0.5,2**-1074,1e100]
        for _ in range(80):
            m,k,n=[rng.randrange(1,6) for _ in range(3)]
            a=[[rng.choice(values) for _ in range(k)] for _ in range(m)]
            b=[[rng.choice(values) for _ in range(n)] for _ in range(k)]
            cols=list(zip(*b))
            self.assertExact(rt._evo_matmul(a,b),[[exact_dot(row,col) for col in cols] for row in a])
            self.assertExact(rt._evo_matmul(a,a[0]),[exact_dot(row,a[0]) for row in a])
            self.assertExact(rt._evo_matmul(a[0],b),[exact_dot(a[0],col) for col in cols])
        self.assertExact(rt._evo_matmul([1e308,1e308,1],[1e308,-1e308,2]),2.0)
        self.assertExact(rt._evo_matmul([[2**80],[2.0]],[[3,4.0]]),[[3*2**80,float(4*2**80)],[6.0,8.0]])
        self.assertExact(rt._evo_matmul([],[]),0)
        self.assertExact(rt._evo_matmul([[],[]],[]),[0,0])
        self.assertExact(rt._evo_matmul([[1,2]],[[],[]]),[[]])
        for a,b in [([1],[1,2]),([[1],[1,2]],[1]),([False],[1]),([float('inf')],[1])]:
            with self.assertRaises(rt.EvoError):rt._evo_matmul(a,b)
        with self.assertRaises(OverflowError):rt._evo_matmul([1e308],[1e308])

    def test_search(self):
        rng=random.Random(8)
        for _ in range(100):
            xs=sorted(rng.choices(range(-5,6),k=rng.randrange(50)))
            for x in range(-7,8):
                expected=xs.index(x) if x in xs else -1
                self.assertEqual(rt.indexof(xs,x),expected)
                self.assertEqual(rt.bsearch(xs,x),expected)
                self.assertEqual(rt.bounds(xs,x),[bisect.bisect_left(xs,x),bisect.bisect_right(xs,x)])
        self.assertEqual(rt.indexof("á😀á","😀"),1)
        self.assertEqual(rt.indexof("á","z"),-1)
        for fn in (rt.bsearch,rt.bounds,rt.indexof):
            with self.assertRaises(rt.EvoError):fn(5,1)

    def test_order(self):
        xs=[[1,'a'],[3,'b'],[3,'c'],[2,'d'],[3,'e']]
        for k in range(8):
            for largest in (True,False):
                calls=[]
                def key(x):calls.append(x);return x[0]
                self.assertEqual(rt.top(iter(xs),k,key,largest),sorted(xs,key=lambda x:x[0],reverse=largest)[:k])
                self.assertEqual(calls,xs if k else [])
        self.assertEqual(rt.top(iter(()),9),[])
        for args in [(xs,-1),(xs,True),(xs,1,7),(xs,1,None,1)]:
            with self.assertRaises(rt.EvoError):rt.top(*args)
        for seqs in ((),([1,1,3],),([1,3],[2,3]),([1,4],[1,3],[2,5])):
            self.assertEqual(rt.merge(*seqs),sorted(x for s in seqs for x in s))
        self.assertEqual(rt._evo_unique(iter([3,1,3,2,1])),[3,1,2])
        with self.assertRaises(TypeError):rt._evo_unique([[1]])

    def test_profiles_and_standalone(self):
        source='print json.stringify([indexof([2,4],4),bsearch([1,2,2],2),bounds([1,2,2],2),top([2,4,3],2),merge([1,3],[2,3]),[[1.5,2]]@[[2],[3]]])'
        expected=[1,1,[1,3],[4,3],[1,2,3,3],[[9.0]]]
        for profile in (None,"data"):self.assertEqual(json.loads(run(source,profile)),expected)
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'f.evo';out=Path(d)/'f.py';src.write_text(source)
            subprocess.run([sys.executable,'evo.py','compile',str(src),'-o',str(out)],check=True,capture_output=True)
            result=subprocess.run([sys.executable,'-I',str(out)],check=True,capture_output=True,text=True)
            self.assertEqual(json.loads(result.stdout),expected)

if __name__=='__main__':unittest.main()
