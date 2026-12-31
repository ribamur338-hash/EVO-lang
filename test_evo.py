import contextlib
import io
import os
import unittest
from pathlib import Path
import evo
ROOT=Path(__file__).resolve().parent
def run(src):
    with contextlib.redirect_stdout(io.StringIO()) as output:evo.run(src)
    return output.getvalue()
class Tests(unittest.TestCase):
    def test_examples(self):
        old=Path.cwd()
        try:
            os.chdir(ROOT)
            for path in sorted((ROOT/"examples").glob("*.evo")):
                with self.subTest(path=path.name):
                    a=run(path.read_text(encoding="utf-8"))
                    with contextlib.redirect_stdout(io.StringIO()) as b:
                        exec(compile(path.with_suffix(".py").read_text(),str(path),"exec"),{})
                    self.assertEqual(a,b.getvalue())
        finally:os.chdir(old)
    def test_control(self):
        self.assertEqual(run("x=0\nwhile x<5:\n    x++\n    if x==2:\n        continue\n    if x==4:\n        break\n    print x"),"1\n3\n")
    def test_aggregate(self):
        self.assertEqual(run("xs=[-1,2,3]\nprint xs.sum(it*it if it>0)\nprint xs.filter(it>0).map(it*2)\nprint xs.count(it>0)"),"13\n[4, 6]\n2\n")
    def test_ternary(self):
        self.assertEqual(run("print true?1:0\nprint false?1/0:7"),"1\n7\n")
    def test_range(self):
        self.assertEqual(run("for i in 2..5:\n    print i"),"2\n3\n4\n")
    def test_errors(self):
        for s in ("fn f(x)=>","if true\n    print 1","print it","const n=1","print @","x=1\n    print x","break"):
            with self.subTest(s=s),self.assertRaises(evo.EvoSyntax):evo.transpile(s)
    def test_precedence(self):
        self.assertEqual(run("print 2+3*4\nprint 2**3**2\nprint not 1==2\nprint [1,2,3][1:3]"),"14\n512\ntrue\n[2, 3]\n")
if __name__=="__main__":unittest.main()
