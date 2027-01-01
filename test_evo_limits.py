import json
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from evo_limits import execute,MAX_SOURCE
from evo_validate import validate,format_plain

ROOT=Path(__file__).resolve().parent

class GateTests(unittest.TestCase):
    def test_syntax_gate(self):
        self.assertEqual(validate("fn f(x)=>x+1"),{"ok":True,"errors":[]})
        result=validate("# comment\nprint @")
        self.assertFalse(result["ok"])
        self.assertEqual(result["errors"][0][:2],[2,"S101"])
    def test_gate_no_execution(self):
        self.assertTrue(validate("print 1/0")["ok"])
        self.assertTrue(validate("import nonexistent")["ok"])
        self.assertEqual(validate("import nonexistent",data=True)["errors"][0][1],"P101")
    def test_gate_policy(self):
        result=validate('print json.read("x")',data=True)
        self.assertEqual(result["errors"][0][:2],[1,"P103"])
        self.assertTrue(validate("print [1,2].sum",data=True)["ok"])
    def test_plain_feedback(self):
        self.assertEqual(format_plain(validate("print 1")),"OK")
        self.assertEqual(format_plain(validate("fn f(x)=>")),"1 S101: incomplete expression")
    def test_gate_stdin(self):
        result=subprocess.run([sys.executable,str(ROOT/"evo.py"),"validate","-","--profile","data"],input="fn f(x)=>",text=True,capture_output=True)
        self.assertEqual(result.returncode,1)
        self.assertEqual(json.loads(result.stdout)["errors"][0][:2],[1,"S101"])

@unittest.skipUnless(sys.platform.startswith("linux"),"Linux resource limits")
class LimitTests(unittest.TestCase):
    def test_output_equivalence(self):
        self.assertEqual(execute("print [1,2,3].sum")["stdout"],"6\n")
        result=execute("test works:\n    assert 1==1",mode="test")
        self.assertEqual(result["status"],"ok")
        self.assertIn("1/1",result["stdout"])
    def test_policy_and_runtime_failures(self):
        denied=execute('print open("x")')
        self.assertEqual(denied["status"],"error")
        self.assertIn("P102",denied["stderr"])
        result=execute("x=1\nprint x/0")
        self.assertEqual(result["status"],"error")
        self.assertIn("Line 2",result["stderr"])
    def test_wall_limit(self):
        result=execute("while true:\n    x=1",wall=.25,cpu=5)
        self.assertEqual(result["status"],"wall_limit")
    def test_cpu_limit(self):
        result=execute("while true:\n    x=1",wall=5,cpu=1)
        self.assertEqual(result["status"],"cpu_limit",result)
    def test_output_limit(self):
        result=execute('for i in 10000:\n    print "abcdefghijklmnop"',output=128)
        self.assertEqual(result["status"],"output_limit",result)
        self.assertLessEqual(len(result["stdout"].encode()),128)
    def test_memory_limit(self):
        result=execute("n=100000000\nx=[0]*n\nprint x.len",memory=64)
        self.assertEqual(result["status"],"memory_error",result)
    def test_parameter_bounds(self):
        for kwargs in ({"wall":float("nan")},{"cpu":0},{"memory":1},{"output":0},{"mode":"bad"}):
            with self.subTest(kwargs=kwargs),self.assertRaises(ValueError):execute("print 1",**kwargs)
        with self.assertRaises(ValueError):execute("x"* (MAX_SOURCE+1))
    def test_unsupported_platform(self):
        with patch("evo_limits.sys.platform","win32"),self.assertRaisesRegex(ValueError,"Linux"):
            execute("print 1")

if __name__=="__main__":unittest.main()
