import contextlib
import io
import json
import tempfile
import subprocess
import sys
import unittest
from pathlib import Path
import evo
from evo_stream import Stream,MAX_BYTES,MAX_LINES
from evo_syntaxfix import plan
from evo_validate import validate

def run(src,profile=None):
    with contextlib.redirect_stdout(io.StringIO()) as out:evo.run(src,profile=profile)
    return out.getvalue()

class NullFallbackTests(unittest.TestCase):
    def test_only_null(self):
        src='print json.stringify([null??9,0??9,false??9,""??9,[]??9,{}??9,3??9])'
        expected=[9,0,False,"",[],{},3]
        for profile in (None,"data"):
            self.assertEqual(json.loads(run(src,profile)),expected)
    def test_lazy_and_once(self):
        src='calls=[]\nfn f(x):\n    calls.append(x)\n    return x\nprint f(0)??f(1)\nprint f(null)??f(2)\nprint json.stringify(calls)'
        self.assertEqual(run(src),"0\n2\n[0, null, 2]\n")
        self.assertEqual(run("print 3??1/0"),"3\n")
        for code in ("print null??1/0","print (1/0)??4"):
            with self.assertRaises(ZeroDivisionError):run(code)
    def test_precedence_and_recovery(self):
        self.assertEqual(run("print null??null??7\nprint null??2+3\nprint false or null??8\nprint null??false?1:2\nprint (1/0)!?null??4\nprint (null??1/0)!?5"),"7\n5\n8\n2\n4\n5\n")
    def test_inside_collection_and_functions(self):
        self.assertEqual(run("f(x)=x??0\nprint [null,2,false].map(f(it))\nprint [null,3].map(it??1)"),"[0, 2, False]\n[1, 3]\n")
        self.assertFalse(evo.audit_source("print 1??2"))
    def test_standalone(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/"f.evo";out=Path(d)/"f.py";src.write_text("print null??3")
            root=Path(__file__).resolve().parent
            subprocess.run([sys.executable,str(root/"evo.py"),"compile",str(src),"-o",str(out)],check=True,capture_output=True)
            result=subprocess.run([sys.executable,"-I",str(out)],check=True,capture_output=True,text=True)
            self.assertEqual(result.stdout,"3\n")

class StreamTests(unittest.TestCase):
    def test_chunk_boundaries(self):
        s=Stream()
        self.assertEqual(s.feed("if tr"),[])
        self.assertEqual(s.feed("ue:\n    pri")[0]["expected"],"suite")
        self.assertEqual(s.feed("nt 1\n")[0]["status"],"complete")
        self.assertEqual(s.finish()["status"],"complete")
    def test_try_handlers(self):
        s=Stream()
        states=s.feed("try:\n    print 1\ncatch:\n    print 2\nfinally:\n    print 3\n")
        self.assertEqual([(x["status"],x.get("expected")) for x in states],
            [("pending","suite"),("pending","handler"),("pending","suite"),("complete",None),("pending","suite"),("complete",None)])
        self.assertEqual(s.finish()["status"],"complete")
    def test_early_failure(self):
        s=Stream()
        events=s.feed("print 1\nprint (\nprint 2\n")
        self.assertEqual([x["status"] for x in events],["complete","invalid"])
        self.assertEqual(s.finish()["status"],"invalid")
        with self.assertRaises(ValueError):s.feed("print 3")
    def test_pending_not_final_valid(self):
        for text in ("if true:\n","try:\n    print 1\n"):
            s=Stream();self.assertEqual(s.feed(text)[-1]["status"],"pending")
            self.assertEqual(s.finish()["status"],"invalid")
        self.assertFalse(validate("if true:")["ok"])
    def test_policy_final_only(self):
        s=Stream(data=True);self.assertEqual(s.feed('print open("x")\n')[0]["status"],"complete")
        self.assertEqual(s.finish()["errors"][0][1],"P102")
    def test_final_partial_and_crlf(self):
        s=Stream();self.assertEqual(s.feed('print "café"\r'),[])
        self.assertEqual(s.feed("\nprint 2")[0]["status"],"complete")
        self.assertEqual(s.finish()["line"],2)
        s=Stream();self.assertEqual(s.feed("print 1+"),[]);self.assertEqual(s.finish()["status"],"invalid")
    def test_line_separator_restrictions(self):
        with self.assertRaises(ValueError):Stream().feed("print 1\rprint 2")
        with self.assertRaises(ValueError):Stream().feed("print 1\u2028print 2")
        s=Stream();s.feed("print 1\r")
        with self.assertRaises(ValueError):s.finish()
    def test_bounds(self):
        with self.assertRaises(ValueError):Stream().feed("x"*(MAX_BYTES+1))
        with self.assertRaises(ValueError):Stream().feed("\n"*(MAX_LINES+1))
    def test_no_dependency_resolution_or_execution(self):
        s=Stream();self.assertEqual(s.feed("import nonexisting\nprint 1/0\n")[-1]["status"],"complete")
        self.assertEqual(s.finish()["status"],"complete")

class MultiRepairTests(unittest.TestCase):
    def test_opt_in_and_three(self):
        src="if true\n    print 1\nelse\n    print 2\nwhile false\n    print 3"
        self.assertIsNone(plan(src)["accepted"])
        self.assertIsNone(plan(src,max_edits=2)["accepted"])
        result=plan(src,max_edits=3)
        self.assertEqual(len(result["edits"]),3)
        self.assertEqual(run(result["source"]),"1\n")
    def test_budget_refusal(self):
        src="if true\n    print 1\nelse\n    print 2"
        result=plan(src,max_edits=2,max_checks=1)
        self.assertTrue(result["budget_exhausted"])
        self.assertIsNone(result["accepted"])
    def test_policy_and_invalid(self):
        for src in ('if true\n    print open("x")\nelse\n    print 2',"if true\n    print (\nelse\n    print 2"):
            self.assertIsNone(plan(src,max_edits=3,data=True)["accepted"])

if __name__=="__main__":unittest.main()
