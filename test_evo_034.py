"""Matrix sparsity, exact scalar rounding, and ordered collection regression."""
import math
import random
import struct
import unittest
from fractions import Fraction
import evo_runtime as rt
from benchmark_matrix_034 import old_matmul,old_mul,old_union,old_chunks,assert_exact

class MatrixCollectionTests(unittest.TestCase):
    def test_exact_scalar_random(self):
        r=random.Random(34)
        floats=[0.0,-0.0,2**-1074,-2**-1074,1e308,-1e308,1e-300,0.1,1.0]
        for _ in range(500):
            v=struct.unpack("d",r.getrandbits(64).to_bytes(8,"little"))[0]
            if math.isfinite(v):floats.append(v)
        ints=[0,1,-1,2**53-1,2**53,2**53+1,-2**53-1,2**1000,2**2000]
        pool=floats+ints
        for a,b in [(r.choice(pool),r.choice(pool)) for _ in range(1800)]+[(a,b) for a in ints for b in floats[:9]]:
            if type(a) is type(b) is int:want=a*b
            else:
                try:want=float(Fraction(a)*Fraction(b))
                except OverflowError:
                    with self.assertRaises(OverflowError):rt._evo_mul(a,b)
                    continue
            assert_exact(rt._evo_mul(a,b),want)
    def test_sparse_matrix(self):
        r=random.Random(34)
        pool=[3,-7,0,0.0,-0.0,0.1,2**-1074,2**80,-0.5]
        for k in (0,1,31,32,63,64,127):
            for n in (1,3,4,9):
                if not k:continue
                a=[]
                for nonzero in (0,k//8,min(k,k//8+1),k):
                    row=[r.choice([0,0.0,-0.0]) for _ in range(k)]
                    for i in r.sample(range(k),nonzero):row[i]=r.choice(pool)
                    a.append(row)
                b=[[r.choice(pool) for _ in range(n)] for _ in range(k)]
                save=[row.copy() for row in a], [row.copy() for row in b]
                assert_exact(rt._evo_matmul(a,b),old_matmul(a,b))
                assert_exact(rt._evo_matmul(a[1],b),old_matmul(a[1],b))
                assert_exact(rt._evo_matmul(a,[r[0] for r in b]),old_matmul(a,[r[0] for r in b]))
                assert_exact(a,save[0]);assert_exact(b,save[1])
        a=[0.0]*64;b=[[1,2,3,4] for _ in a]
        assert_exact(rt._evo_matmul(a,b),[0.0]*4)
        a[0]=1e308;b[0][0]=1e308
        with self.assertRaises(OverflowError):rt._evo_matmul(a,b)
        b[0][0]=True
        with self.assertRaises(rt.EvoError):rt._evo_matmul([0]*64,b)
    def test_elementwise_shapes(self):
        for a,b in [([],2),([[],[]],2),([[1,2],[3,4]],-0.0),([2**100,2**53+1],[0.1,-0.5]),(-1.0,[0,0.0,2**90,2**-1074]),([[1.0],[2]],[[3],[4.0]])]:
            assert_exact(rt._evo_mul(a,b),old_mul(a,b))
        for a,b in [([1],[1,2]),([[1],[1,2]],1),([True],1),([float("nan")],0),([float("inf")],0)]:
            with self.assertRaises(rt.EvoError):rt._evo_mul(a,b)
    def test_union_first_rep_and_validation(self):
        left=[True,0.0,"a",1];right=[1,-0.0,"b",False,"b"]
        assert_exact(rt._evo_setop(iter(left),iter(right),"union"),old_union(left,right))
        seen=[]
        def side(xs):
            for x in xs:seen.append(x);yield x
        self.assertEqual(rt._evo_setop(side([1,2]),side([2,3]),"union"),[1,2,3])
        self.assertEqual(seen,[1,2,2,3])
        with self.assertRaises(TypeError):rt._evo_setop([1],[[2]],"union")
        for a,b in [([],[]),([1,1],[1]),([1,2],[3,4])]:
            self.assertEqual(rt._evo_setop(a,b,"union"),old_union(a,b))
    def test_chunks(self):
        for xs in ([],[1,2,3,4,5],["a","b"],list(range(100))):
            for n in (1,2,7,10**40):
                assert_exact(rt.chunks(xs,n),old_chunks(xs,n))
                assert_exact(rt.chunks(iter(xs),n),old_chunks(xs,n))
        self.assertEqual(rt.chunks("abc",2),[["a","b"],["c"]])
        row=[1];xs=[row,row];y=rt.chunks(xs,1)
        self.assertIs(y[0][0],row);y[0].append(2);self.assertEqual(xs,[row,row])
        for n in (0,-1,True,1.0):
            with self.assertRaises(rt.EvoError):rt.chunks([],n)
if __name__=="__main__":unittest.main()
