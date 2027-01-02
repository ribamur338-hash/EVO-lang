import itertools
import unittest
import evo
import evo_runtime as rt

class SpanTests(unittest.TestCase):
    def test_roundtrip(self):
        for size in range(10):
            for mask in itertools.product((0,1), repeat=size):
                pairs=rt.spans(iter(mask))
                self.assertEqual([i for a,b in pairs for i in range(a,b)],
                                 [i for i,v in enumerate(mask) if v])
                self.assertTrue(all(0<=a<b<=size for a,b in pairs))
                self.assertTrue(all(x[1]<y[0] for x,y in zip(pairs,pairs[1:])))
    def test_once(self):
        seen=[]
        xs=[3,0,-1,2]
        self.assertEqual(rt.spans(iter(xs),lambda v:seen.append(v) or v>0),[[0,1],[3,4]])
        self.assertEqual(seen,[3,0,-1,2])
        self.assertEqual(xs,seen)
    def test_errors(self):
        with self.assertRaises(rt.EvoError):rt.spans([],None)
        with self.assertRaises(ZeroDivisionError):rt.spans([1,0],lambda x:1/x)
    def test_profiles(self):
        for profile in (None,'data'):
            _,ns=evo._execute('solve(x)=spans(x,v=>v>=70)','<test>',profile=profile)
            self.assertEqual(ns['solve']([70,69,75,80]),[[0,1],[2,4]])
    def test_existing_name(self):
        _,ns=evo._execute('spans(x)=x+1','<test>')
        self.assertEqual(ns['spans'](5),6)
