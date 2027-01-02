"""Dynamic programming and combinatorial regression tests."""
import itertools
import json
import math
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import evo_runtime as rt
from test_evo_019 import run

def full_lcs(a,b):
    d=[[0]*(len(b)+1) for _ in range(len(a)+1)]
    for i,x in enumerate(a,1):
        for j,y in enumerate(b,1):
            d[i][j]=d[i-1][j-1]+1 if x==y else max(d[i-1][j],d[i][j-1])
    return d[-1][-1]

def full_edit(a,b):
    d=[[i]+[0]*len(b) for i in range(len(a)+1)]
    d[0]=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        for j,y in enumerate(b,1):d[i][j]=min(d[i-1][j]+1,d[i][j-1]+1,d[i-1][j-1]+(x!=y))
    return d[-1][-1]

class DynamicTests(unittest.TestCase):
    def test_combinatorics(self):
        for n in range(25):
            for k in range(n+3):
                self.assertEqual(rt.comb(n,k),math.comb(n,k))
                self.assertEqual(rt.perm(n,k),math.perm(n,k))
        self.assertEqual(rt.comb(1000,500),math.comb(1000,500))
        for fn in (rt.comb,rt.perm):
            for args in ((-1,0),(1,-1),(True,1),(3,1.0)):
                with self.assertRaises(rt.EvoError):fn(*args)

    def test_memo(self):
        calls=[]
        def f(n):
            calls.append(n)
            return n if n<2 else cached(n-1)+cached(n-2)
        cached=rt.memo(f,None)
        self.assertEqual(cached(30),832040)
        self.assertEqual(len(calls),31)
        self.assertEqual(cached(30),832040)
        self.assertEqual(len(calls),31)
        calls=[]
        def typed(x):calls.append(x);return type(x)
        cached=rt.memo(typed,2)
        self.assertIs(cached(1),int);self.assertIs(cached(True),bool)
        self.assertIs(cached(1.0),float);self.assertIs(cached(1),int)
        self.assertEqual(len(calls),4)
        self.assertIs(cached(1),int);self.assertEqual(len(calls),4)
        with self.assertRaises(TypeError):cached([])
        uncached=rt.memo(typed,0)
        self.assertIs(uncached([]),list)
        shared=rt.memo(lambda x:[x])
        self.assertIs(shared(1),shared(1))
        errors=[]
        def bad(x):errors.append(x);raise ValueError("retry")
        cached=rt.memo(bad)
        for _ in range(2):
            with self.assertRaises(ValueError):cached(1)
        self.assertEqual(errors,[1,1])
        for fn,limit in ((3,2),(typed,-1),(typed,True),(typed,2.0)):
            with self.assertRaises(rt.EvoError):rt.memo(fn,limit)

    def test_sequences(self):
        rng=random.Random(30)
        for _ in range(400):
            a=[rng.choice("ab😀é") for _ in range(rng.randrange(22))]
            b=[rng.choice("ab😀é") for _ in range(rng.randrange(22))]
            for u,v in ((a,b),("".join(a),"".join(b))):
                self.assertEqual(rt.lcs(u,v),full_lcs(u,v))
                self.assertEqual(rt.editdist(u,v),full_edit(u,v))
        # Wide alphabet uses scalar fallback; unhashable list elements allowed.
        a="".join(chr(0x1000+i) for i in range(300));b=a[::-1]
        self.assertEqual(rt.lcs(a,b),1)
        self.assertEqual(rt.editdist(a,b),full_edit(a,b))
        self.assertEqual(rt.lcs([[1],{"k":2}],[{"k":2}]),1)
        self.assertEqual(rt.editdist([[1],{"k":2}],[{"k":2}]),1)
        for fn in (rt.lcs,rt.editdist):
            for a,b in ((1,2),("abc",["a"]),(None,None)):
                with self.assertRaises(rt.EvoError):fn(a,b)

    def test_lis(self):
        rng=random.Random(31)
        for _ in range(200):
            xs=[rng.randrange(-5,6) for _ in range(rng.randrange(35))]
            d=[]
            for i,v in enumerate(xs):d.append(1+max((d[j] for j in range(i) if xs[j]<v),default=0))
            self.assertEqual(rt.lis(xs),max(d,default=0))
        self.assertEqual(rt.lis([1,1,1,2]),2)
        self.assertEqual(rt.lis([2**100,1.5,2**101]),2)
        for xs in ([1,True],[float("inf")],"123"):
            with self.assertRaises(rt.EvoError):rt.lis(xs)

    def test_subsets_and_knapsack(self):
        rng=random.Random(32)
        for _ in range(160):
            items=[[rng.randrange(10),rng.randrange(20)] for _ in range(rng.randrange(9))]
            xs=[w for w,_ in items];cap=rng.randrange(30)
            candidates=[(sum(w for (w,v),b in zip(items,bits) if b),sum(v for (w,v),b in zip(items,bits) if b))
                        for bits in itertools.product((0,1),repeat=len(items))]
            self.assertEqual(rt.subsetsum(xs,cap),any(w==cap for w,v in candidates))
            self.assertEqual(rt.knapsack(items,cap),max(v for w,v in candidates if w<=cap))
        # Test sparse branches with a separately enumerated oracle.
        for _ in range(30):
            items=[[rng.randrange(1,8)*10**7+rng.randrange(5),rng.randrange(20)] for _ in range(7)]
            xs=[w for w,_ in items];cap=rng.randrange(2,20)*10**7+rng.randrange(5)
            candidates=[(sum(w for (w,v),b in zip(items,bits) if b),sum(v for (w,v),b in zip(items,bits) if b))
                        for bits in itertools.product((0,1),repeat=len(items))]
            self.assertEqual(rt.subsetsum(xs,cap),any(w==cap for w,v in candidates))
            self.assertEqual(rt.knapsack(items,cap),max(v for w,v in candidates if w<=cap))
        n=10**100
        self.assertTrue(rt.subsetsum([n,n+1,n+2],2*n+1))
        self.assertFalse(rt.subsetsum([n,n+1],n-1))
        self.assertEqual(rt.knapsack([[n,10],[n+1,20],[0,2]],n+1),22)
        self.assertEqual(rt.knapsack([[10**10,3],[2*10**10,5]],10**10),3)
        self.assertEqual(rt.knapsack([[0,5],[0,6],[1,9]],0),11)
        self.assertFalse(rt.subsetsum([2],4))
        for fn,args in ((rt.subsetsum,([2,-1],2)),(rt.subsetsum,([True],1)),(rt.subsetsum,([],True)),
                        (rt.knapsack,([[1,2],[-1,3]],1)),(rt.knapsack,([[1,-1]],0)),(rt.knapsack,([[1]],0))):
            with self.assertRaises(rt.EvoError):fn(*args)

    def test_selective_dynamic(self):
        from evo_bench.selective import select,render
        prompt="Find the longest common subsequence using dynamic programming."
        cards,reason=select(prompt,"algorithms","function")
        self.assertIsNone(reason)
        self.assertIn("dynamic",cards)
        self.assertIn("lcs(a,b)",render(prompt,"algorithms","function"))
        self.assertNotIn("dynamic",select("Compute the sum of a list.","data","function")[0])

    def test_profiles_and_standalone(self):
        src='f(x)=x*x\nc=memo(f,4)\nprint json.stringify([comb(6,2),perm(6,2),lis([3,1,2]),lcs("abc","ac"),editdist("cat","cut"),subsetsum([2,4],6),knapsack([[2,3],[3,4]],3),c(5),c(5)])'
        expected=[15,30,2,2,1,True,4,25,25]
        for profile in (None,"data"):self.assertEqual(json.loads(run(src,profile)),expected)
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"f.evo";out=Path(d)/"f.py";f.write_text(src)
            subprocess.run([sys.executable,"evo.py","compile",str(f),"-o",str(out)],check=True,capture_output=True)
            result=subprocess.run([sys.executable,"-I",str(out)],check=True,capture_output=True,text=True)
            self.assertEqual(json.loads(result.stdout),expected)

if __name__=="__main__":unittest.main()
