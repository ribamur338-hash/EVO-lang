import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import evo
import evo_optimize as opt

# Character scorer is only a deterministic algorithm-test fixture; real
# token measurement is in benchmark_optimize.py using both tiktoken encodings.
def fake(s):return {k:len(s) for k in opt.ENCODINGS}

class OptimizerTests(unittest.TestCase):
    def less(self,source):
        result=opt.optimize(source,counter=fake)
        self.assertEqual(opt.fingerprint(source),opt.fingerprint(result["source"]))
        self.assertLess(result["after"][opt.ENCODINGS[0]],result["before"][opt.ENCODINGS[0]])
        return result["source"]
    def test_aliases(self):
        src="xs = [1, 2, 3]\nx += 1\nprint sum(xs), len(xs), not x\n"
        actual=self.less(src)
        self.assertIn("x++",actual)
        self.assertIn("xs.sum",actual)
        self.assertIn("xs.len",actual)
        self.assertIn("!x",actual)
    def test_precedence_and_strings(self):
        src='print (1 + 2) * 3, "not # x += 1", (1+2)**2 # unchanged\n'
        actual=self.less(src)
        self.assertIn("(1+2)*3",actual)
        self.assertIn("not # x += 1",actual)
        self.assertIn("# unchanged",actual)
        with contextlib.redirect_stdout(io.StringIO()) as a:evo.run(src)
        with contextlib.redirect_stdout(io.StringIO()) as b:evo.run(actual)
        self.assertEqual(a.getvalue(),b.getvalue())
    def test_no_diagnostics_changes(self):
        for src in ("assert not true","throws (1+2)","assert (1+2)==4"):
            with self.subTest(src=src):
                result=opt.optimize(src,counter=fake)
                self.assertEqual(opt.fingerprint(src),opt.fingerprint(result["source"]))
    def test_import_metadata_and_no_reads(self):
        src="import missing as m\nvalue = (1 + 2)\n"
        result=self.less(src)
        self.assertIn("import missing as m",result)
    def test_scope_and_calls(self):
        src="fn f(x)=>x*2\nfn sum(x)=>[x]\nx=[1,2]\nprint sum(x)\nprint (x=>x+1)(2)\n"
        self.assertEqual(opt.fingerprint(src),opt.fingerprint(opt.optimize(src,counter=fake)["source"]))
    def test_budget_and_no_increase(self):
        result=opt.optimize("print  ( 1 + 2 )",counter=fake,max_checks=1)
        self.assertLessEqual(result["checks"],1)
        self.assertTrue(result["budget_exhausted"])
        def opposed(s):return dict(zip(opt.ENCODINGS,(len(s),10000-len(s))))
        result=opt.optimize("print 1 + 2",counter=opposed)
        self.assertEqual(result["source"],"print 1 + 2")
    def test_invalid_source_and_budget(self):
        with self.assertRaises(evo.EvoSyntax):opt.optimize("fn f(x)=>",counter=fake)
        with self.assertRaises(ValueError):opt.optimize("print 1",max_checks=0,counter=fake)
        with self.assertRaises(ValueError):opt.optimize("x"*(opt.MAX_SOURCE+1),counter=fake)
    def test_cli_preview_apply_bom_crlf(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.evo"
            original=b"\xef\xbb\xbfprint  (1 + 2)\r\n"
            p.write_bytes(original)
            with patch("evo_optimize.token_counter",return_value=fake),contextlib.redirect_stdout(io.StringIO()) as out:
                opt.cli(p,as_json=True)
            self.assertEqual(p.read_bytes(),original)
            self.assertFalse(json.loads(out.getvalue())["applied"])
            with patch("evo_optimize.token_counter",return_value=fake),contextlib.redirect_stdout(io.StringIO()):
                opt.cli(p,write=True)
            self.assertTrue(p.read_bytes().startswith(b"\xef\xbb\xbf"))
            self.assertTrue(p.read_bytes().endswith(b"\r\n"))
            self.assertNotEqual(p.read_bytes(),original)
    def test_real_tokenizer_optional(self):
        try:counter=opt.token_counter()
        except ValueError:self.skipTest("tiktoken optional")
        source="xs = [1, 2, 3]\nprint sum(xs), len(xs)\n"
        result=opt.optimize(source,counter=counter)
        self.assertEqual(result["after"],counter(result["source"]))
        self.assertTrue(all(result["after"][k]<=result["before"][k] for k in opt.ENCODINGS))


class ShortFunctionTests(unittest.TestCase):
    def test_equivalent_declarations(self):
        for short,long in (("add(a,b=2)=a+b","fn add(a,b=2)=>a+b"),
                           ("f()=3","fn f()=>3"),("make(n)=x=>x*n","fn make(n)=>x=>x*n")):
            with self.subTest(short=short):
                self.assertEqual(opt.fingerprint(short),opt.fingerprint(long))
    def test_closure_and_scope(self):
        src="make(x)=y=>x+y\nf=make(3)\nprint f(4)\n"
        with contextlib.redirect_stdout(io.StringIO()) as out:evo.run(src)
        self.assertEqual(out.getvalue(),"7\n")
        self.assertTrue(evo.audit_source(src)==[])
    def test_module_export(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"main.evo"
            (Path(d)/"mod.evo").write_text("add(x)=x+1")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                evo.run("import mod\nprint mod.add(4)",str(p))
            self.assertEqual(out.getvalue(),"5\n")
    def test_invalid_declarations(self):
        for s in ("f(x,x)=x","f(x=1,y)=y","f(int x)=x","f(x)=","f(1)=2","f(x[0])=1"):
            with self.subTest(s=s),self.assertRaises(evo.EvoSyntax):evo.transpile(s)
    def test_optimizer_short_form(self):
        src="fn f(x)=>x+1"
        result=opt.optimize(src,counter=fake)
        self.assertEqual(result["source"],"f(x)=x+1")

if __name__=="__main__":unittest.main()
