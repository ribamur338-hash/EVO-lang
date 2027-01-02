import json
import itertools
import unittest
from unittest.mock import patch
from fractions import Fraction
import evo
import evo_runtime as rt
from evo_bench import masks

class Extensions036(unittest.TestCase):
    def test_diff_exhaustive(self):
        for n in range(6):
            for xs in itertools.product((-2,0,3),repeat=n):
                self.assertEqual(rt.diff(iter(xs)),[b-a for a,b in zip(xs,xs[1:])])
        for a,b in [(2**53+1,float(2**53)),(10**300,1.0),(1.5,-2),(0.1,0.2),(-0.,0.)]:
            self.assertEqual(rt.diff([a,b]),[float(Fraction(b)-Fraction(a))])
        for xs in [[True],[float('nan')],[1,float('inf')],['x']]:
            with self.assertRaises(rt.EvoError):rt.diff(xs)
        with self.assertRaises(OverflowError):rt.diff([-1e308,1e308])
    def test_windows(self):
        for n in range(1,8):
            for size in range(7):
                xs=list(range(size))
                want=[xs[i:i+n] for i in range(size-n+1)]
                self.assertEqual(rt.windows(xs,n),want)
                self.assertEqual(rt.windows(iter(xs),n),want)
        self.assertEqual(rt.windows(iter([1]),10**100),[])
        x=rt.windows([1,2,3],2);x[0][1]=9
        self.assertEqual(x,[[1,9],[2,3]])
        for n in [0,-1,True,1.5]:
            with self.assertRaises(rt.EvoError):rt.windows([],n)
    def test_rle(self):
        for n in range(8):
            for xs in itertools.product((0,1),repeat=n):
                self.assertEqual(rt.rle(iter(xs)),[[k,len(list(g))] for k,g in itertools.groupby(xs)])
        x=[1];y=[1]
        self.assertIs(rt.rle([x,y])[0][0],x)
        self.assertEqual(rt.rle([[1],[1],[],[1]]),[[[1],2],[[],1],[[1],1]])
    def test_profiles(self):
        for profile in (None,'data'):
            _,ns=evo._execute('solve(x)=[diff(x),windows(x,2),rle(x),spans(x)]','<test>',profile=profile)
            self.assertEqual(ns['solve']([1,1,0]),[[0,-1],[[1,1],[1,0]],[[1,2],[0,1]],[[0,2]]])
    def test_selective_guidance(self):
        from evo_bench import selective,lean
        for render in (selective.render,lean.render):
            self.assertIn('spans(xs',render('Find contiguous matching spans in a mask.','data','function'))
            self.assertNotIn('spans(xs',render('Calculate an integer quotient.','math','function'))
    def test_standalone(self):
        import subprocess,sys,tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'seq.evo';out=Path(d)/'seq.py'
            src.write_text('print json.stringify([diff([1,4]),windows([1,2],2),rle([1,1]),spans([0,1])])')
            root=Path(evo.__file__)
            subprocess.run([sys.executable,str(root),'compile',str(src),'-o',str(out)],check=True,capture_output=True)
            result=subprocess.run([sys.executable,str(out)],check=True,capture_output=True,text=True,cwd=d)
            self.assertEqual(json.loads(result.stdout),[[3],[[1,2]],[[1,2]],[[1,2]]])
    def test_typed_fast_and_fallback(self):
        seen=[]
        @rt._evo_typed
        def f(x:'int', y:'int'=2)->'int':
            seen.append((x,y));return x+y
        self.assertEqual([f(1,3),f(1),f(x=1,y=4)],[4,3,5])
        for args in [(True,2),(1,False),(),(1,2,3)]:
            with self.assertRaises(TypeError):f(*args)
        self.assertEqual(seen,[(1,3),(1,2),(1,4)])
        @rt._evo_typed
        def bad(x:'int')->'int':return False
        with self.assertRaisesRegex(TypeError,'bad return'):bad(1)
    def test_mask_validation(self):
        for msg in ['[]','null','["b",true,"1"]','["b",1,"2"]','["x",0,[]]',
                    '["i",2,[1,1]]','["i",1,[1]]','["e",1,[0]]','["e",1,[1,0]]',
                    '["i",1,[true]]','["e",1000001,[]]','[', '["b",1,"é"]']:
            with self.subTest(msg=msg),self.assertRaises(ValueError):masks.decode(msg)
        self.assertEqual(masks.decode('["e",3,[0,3]]'),[1,1,1])
        with patch.object(masks,'MAX_BITS',3):
            with self.assertRaises(ValueError):masks.encode(itertools.repeat(1))
        with patch.object(masks,'MAX_BYTES',5):
            with self.assertRaises(ValueError):masks.decode('["b",0,""]')
    def test_mask_roundtrip(self):
        try:import tiktoken
        except ImportError:self.skipTest('optional tiktoken')
        for n in range(10):
            for xs in itertools.product((0,1),repeat=n):
                self.assertEqual(masks.decode(masks.encode(xs)[0]),list(xs))
