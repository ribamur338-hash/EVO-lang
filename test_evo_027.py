"""Algorithm regressions: exact results, short-circuiting and profile execution."""
import itertools
import json
import math
import random
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path
import evo_runtime as rt
from test_evo_019 import run

def brute_prime(n):
    return n>=2 and all(n%d for d in range(2,math.isqrt(n)+1))

class AlgorithmTests(unittest.TestCase):
    def test_prime_exact(self):
        for n in range(-5,12000):
            self.assertEqual(rt.isprime(n),brute_prime(n),n)
        rng=random.Random(27)
        for _ in range(100):
            n=rng.randrange(10**5,10**8)
            self.assertEqual(rt.isprime(n),brute_prime(n),n)
        for n in (341550071728321,3825123056546413051,2**64-1,2**64+1,(2**64+13)**2):
            self.assertFalse(rt.isprime(n),n)
        self.assertTrue(rt.isprime(2**61-1))
        self.assertTrue(rt.isprime(18446744073709551557))
    def test_sieve(self):
        for n in range(0,200):
            self.assertEqual(rt.primes(n),[p for p in range(n) if brute_prime(p)])
        self.assertEqual(len(rt.primes(100000)),9592)
        self.assertEqual(rt.primes(1000),[p for p in range(1000) if brute_prime(p)])
    def test_fibonacci(self):
        a,b=0,1
        for n in range(501):
            self.assertEqual(rt.fib(n),a)
            a,b=b,a+b
        n=10000;a,b=rt.fib(n),rt.fib(n+1)
        self.assertEqual(rt.fib(2*n),a*(2*b-a))
        self.assertEqual(rt.fib(2*n+1),a*a+b*b)
    def test_digits_and_product(self):
        for radix in range(2,37):
            for n in (0,1,123,2**200+37):
                ds=rt.digits(n,radix);self.assertTrue(all(0<=d<radix for d in ds))
                self.assertEqual(rt.fold(ds,0,lambda a,v:a*radix+v),n)
                self.assertEqual(rt.prod(ds),math.prod(ds))
        self.assertEqual(rt.digits(0),[0])
        self.assertEqual(rt.prod([]),1)
        values=[1e308,1e308,1e-308]
        self.assertEqual(rt.prod(values),float(math.prod(map(Fraction,values))))
        self.assertEqual(rt.prod([2.0,3]),6.0)
        self.assertIs(type(rt.prod([2.0,3])),float)
    def test_scans_and_early_exit(self):
        for seq in itertools.product(range(-2,3),repeat=4):
            self.assertEqual(rt.scanmax(seq,0,lambda a,v:max(v,a+v)),
                             max(sum(seq[i:j]) for i in range(len(seq)) for j in range(i+1,len(seq)+1)))
        calls=[]
        def advance(a,v):calls.append(("step",v));return a+v
        def valid(a):calls.append(("check",a));return a>=0
        def stream():
            yield 1;yield -2
            raise AssertionError("guardfold must not consume beyond rejected prefix")
        self.assertIsNone(rt.guardfold(stream(),0,advance,valid))
        self.assertEqual(calls,[("step",1),("check",1),("step",-2),("check",-1)])
        self.assertEqual(rt.guardfold([],3,advance,valid),3)
        self.assertEqual(rt.scanmax([-3,-2],0,lambda a,v:v),-2)
        with self.assertRaises(rt.EvoError):rt.scanmax([],0,advance)
    def test_run_reductions(self):
        for seq in itertools.product(range(3),repeat=5):
            for pred in (lambda a,b:a<b,lambda a,b:a==b):
                groups=rt.runs(seq,pred)
                self.assertEqual(rt.maxrun(iter(seq),pred),max(map(len,groups),default=0))
                self.assertEqual(rt.runheads(iter(seq),pred),[g[0] for g in groups])
        calls=[]
        def pred(a,b):calls.append((a,b));return a<b
        self.assertEqual(rt.runheads([1,3,2,4],pred),[1,2])
        self.assertEqual(calls,[(1,3),(3,2),(2,4)])
        self.assertEqual(rt.maxrun([],pred),0)
        self.assertEqual(rt.runheads([],pred),[])
    def test_invalid_inputs(self):
        bad=[(rt.fib,(-1,)),(rt.fib,(False,)),(rt.digits,(-1,)),(rt.digits,(1,1)),
             (rt.digits,(1,37)),(rt.digits,(True,2)),(rt.prod,([1,True],)),(rt.prod,([float("inf")],)),
             (rt.maxrun,([],1)),(rt.runheads,([],1)),(rt.scanmax,([1],0,1)),(rt.guardfold,([],0,1,lambda x:True))]
        for fn,args in bad:
            with self.subTest(fn=fn.__name__),self.assertRaises(rt.EvoError):fn(*args)
    def test_profiles_and_standalone(self):
        src='print json.stringify([fib(10),digits(20,2),prod([2,3,4]),scanmax([1,2],0,(a,b)=>a+b),maxrun([1,2,1],(a,b)=>a<b),runheads([1,1,2],(a,b)=>a==b),guardfold([1,-3],0,(a,b)=>a+b,v=>v>=0)])'
        expected=[55,[1,0,1,0,0],24,3,2,[1,2],None]
        for profile in (None,"data"):
            self.assertEqual(json.loads(run(src,profile)),expected)
        with tempfile.TemporaryDirectory() as d:
            srcfile=Path(d)/"f.evo";out=Path(d)/"f.py";srcfile.write_text(src)
            subprocess.run([sys.executable,"evo.py","compile",str(srcfile),"-o",str(out)],check=True,capture_output=True)
            result=subprocess.run([sys.executable,"-I",str(out)],check=True,capture_output=True,text=True)
            self.assertEqual(json.loads(result.stdout),expected)

if __name__=="__main__":unittest.main()
