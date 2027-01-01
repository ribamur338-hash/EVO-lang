import json
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path
from evo_constrain import build,mask
from evo_syntaxfix import plan,cli
from evo_validate import validate

class BytesFixture:
    """Algorithm fixture only; real tiktoken regression below."""
    def encode_ordinary(self,s):return list(s.encode("utf-8"))
    def decode_bytes(self,ids):return bytes(ids)

class ConstraintTests(unittest.TestCase):
    def make(self,prefix,suffixes,**kwargs):
        return build({"prefix":prefix,"suffixes":suffixes},encoder=BytesFixture(),**kwargs)
    def test_syntax_and_policy(self):
        r=self.make("print ",["1","1+","open(\"x\")","2","2"],data=True)
        self.assertEqual([x["index"] for x in r["accepted"]],[0,3])
        self.assertEqual([x["errors"][0][1] for x in r["rejected"]],["S101","P102","C102"])
    def test_mask_prefix_terminal_and_invalid(self):
        r=self.make("print ",["1","12","1+2"])
        self.assertEqual(mask(r,[]),{"allowed":[49],"terminal":None,"valid_prefix":True})
        self.assertEqual(mask(r,[49])["terminal"],0)
        self.assertEqual(mask(r,[49])["allowed"],[43,50])
        self.assertEqual(mask(r,[49,50])["terminal"],1)
        self.assertFalse(mask(r,[49,51])["valid_prefix"])
        self.assertFalse(mask(r,[True])["valid_prefix"])
        self.assertEqual(mask(json.loads(json.dumps(r)),[49,50])["terminal"],1)
    def test_empty_suffix(self):
        r=self.make("print 1",["","\nprint 2"])
        self.assertEqual(mask(r,[])["terminal"],0)
        self.assertEqual(mask(r,[])["allowed"],[10])
    def test_no_candidates(self):
        r=self.make("print ",["1+","("])
        self.assertFalse(r["accepted"])
        self.assertEqual(mask(r,[])["allowed"],[])
        self.assertIsNone(mask(r,[])["terminal"])
    def test_reference(self):
        r=build({"prefix":"solve(xs)=","suffixes":["xs.sum","sum(xs)","xs.len","xs.sum("],"reference":"solve(xs)=xs.sum"},data=True,encoder=BytesFixture())
        self.assertEqual({x["index"] for x in r["accepted"]},{0,1})
        self.assertEqual(r["rejected"][0]["errors"][0][1],"C101")
    def test_invalid_reference(self):
        with self.assertRaises(ValueError):build({"prefix":"","suffixes":["print 1"],"reference":"print ("},encoder=BytesFixture())
    def test_bounds(self):
        for request in ({},{"prefix":"","suffixes":[]},{"prefix":"","suffixes":["x"]*129},{"prefix":"","suffixes":["x"*8193]},{"prefix":"","suffixes":[1]}):
            with self.subTest(request=str(request)[:80]),self.assertRaises(ValueError):build(request,encoder=BytesFixture())
    def test_real_encoding(self):
        try:import tiktoken
        except ImportError:self.skipTest("tiktoken optional")
        for name in ("o200k_base","cl100k_base"):
            enc=tiktoken.get_encoding(name)
            r=build({"prefix":"print ","suffixes":['"café"','"💡"','1+2','1+']},encoding=name)
            for x in r["accepted"]:
                ids=x["tokens"]
                self.assertEqual(enc.decode(ids),x["suffix"])
                for i,token in enumerate(ids):self.assertIn(token,mask(r,ids[:i])["allowed"])
                self.assertEqual(mask(r,ids)["terminal"],x["index"])
    def test_cli_optional(self):
        try:import tiktoken
        except ImportError:self.skipTest("tiktoken optional")
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"req.json";p.write_text(json.dumps({"prefix":"print ","suffixes":["1","1+"]}))
            root=Path(__file__).resolve().parent
            cmd=[sys.executable,str(root/"evo.py"),"constrain",str(p)]
            a=subprocess.run(cmd,capture_output=True,text=True,check=True)
            r=json.loads(a.stdout)
            b=subprocess.run(cmd+["--emitted"],capture_output=True,text=True,check=True)
            self.assertEqual(json.loads(b.stdout),mask(r,[]))

class SyntaxRepairTests(unittest.TestCase):
    def test_header_cases(self):
        for s in ("if true\n    print 1","for x in [1]\n    print x","while false\n    print 0","fn f(x)\n    return x","test works\n    assert true","try\n    print 1\ncatch:\n    print 0","try:\n    print 1\ncatch e\n    print e","if true:\n    print 1\nelse\n    print 2","try:\n    print 1\nfinally\n    print 2","if false:\n    print 1\nelif true\n    print 2"):
            with self.subTest(source=s):
                result=plan(s)
                self.assertIsNotNone(result["accepted"],result)
                self.assertEqual(len(result["source"]),len(s)+1)
                self.assertTrue(validate(result["source"])["ok"])
    def test_refusals(self):
        for s in ("if true","print (1+2","fn f(x)=>","if true\n    print 1\nelse\n    print 2","if true:\n    print 1","if @\n    print 1","x()\n    print 1","if true\n    print 1\nprint ("):
            with self.subTest(source=s):self.assertIsNone(plan(s)["accepted"])
    def test_policy_and_no_execution(self):
        src='if true\n    print open("x")'
        self.assertIsNotNone(plan(src)["accepted"])
        self.assertIsNone(plan(src,data=True)["accepted"])
        self.assertIsNotNone(plan("if true\n    print 1/0")["accepted"])
        self.assertIsNotNone(plan("import missing\nif true\n    print 1")["accepted"]) # syntax only
    def test_comment_crlf_bom(self):
        import contextlib,io
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"file.evo"
            raw=b"\xef\xbb\xbfif true # header\r\n    print 1\r\n";p.write_bytes(raw)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli(p),0)
                self.assertEqual(p.read_bytes(),raw)
                self.assertEqual(cli(p,write=True),0)
            self.assertEqual(p.read_bytes(),raw.replace(b"true #",b"true: #"))

if __name__=="__main__":unittest.main()
