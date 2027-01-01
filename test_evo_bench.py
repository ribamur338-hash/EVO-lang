import json
import tempfile
import unittest
from pathlib import Path
from evo_bench.catalog import TASKS
from evo_bench.build import generate
from evo_bench.runner import load_suite,render_prompt,evaluate,equal_json,schedule,check_files,read_candidate

class BenchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest,cls.tasks,cls.cases,cls.refs=load_suite()
    def test_manifest(self):
        self.assertEqual(len(TASKS),100)
        self.assertEqual(self.manifest["cases"],300)
        self.assertFalse(self.manifest["independently_authored"])
        self.assertEqual(self.manifest["categories"],{"data":25,"algorithms":20,"math":15,"text_json":15,"modules":15,"repair":10})
        for id,task in self.tasks.items():
            self.assertEqual(len(self.cases[id]),3)
            for lang,files in self.refs[id].items():check_files(task,lang,files)
    def test_regeneration_and_tamper(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(generate(d),self.manifest)
            self.assertEqual(load_suite(d)[0],self.manifest)
            p=Path(d)/"cases.json";p.write_bytes(p.read_bytes()+b" ")
            with self.assertRaisesRegex(ValueError,"hash mismatch"):load_suite(d)
    def test_prompt_no_fixtures(self):
        p=render_prompt(self.tasks["positive_sum"],"evo")
        self.assertNotIn("expected",p)
        self.assertNotIn("[-2, 3, 4]",p)
        self.assertNotIn(self.refs["positive_sum"]["evo"]["main.evo"],p)
        p=render_prompt(self.tasks["repair_null"],"evo")
        self.assertIn("solve(x)=x or 7",p)
        self.assertNotIn("solve(x)=x??7",p)
        p=render_prompt(self.tasks["module_invoice"],"python")
        self.assertIn("helper.py",p)
    def test_json_equality(self):
        self.assertTrue(equal_json({"a":3},{"a":3.0}))
        self.assertFalse(equal_json([True],[1]))
        self.assertFalse(equal_json([1,2],[2,1]))
        self.assertFalse(equal_json(None,0))
    def test_trust_gate(self):
        with self.assertRaisesRegex(ValueError,"not isolated"):evaluate(self.tasks["size"],self.cases["size"],"evo",self.refs["size"]["evo"])
    def test_schedule(self):
        a=schedule(self.tasks,["evo","python"],3,17)
        self.assertEqual(len(a),600)
        self.assertEqual(a,schedule(self.tasks,["evo","python"],3,17))
        self.assertNotEqual(a,schedule(self.tasks,["evo","python"],3,18))
        self.assertEqual(len({(r["task"],r["language"],r["repeat"]) for r in a}),600)
    def test_trusted_reference_smoke(self):
        for id in ("json_parse","substring_count","module_invoice","repair_null"):
            for lang in ("evo","python"):
                with self.subTest(id=id,language=lang):
                    result=evaluate(self.tasks[id],self.cases[id],lang,self.refs[id][lang],trusted_local=True)
                    self.assertEqual(result["passed"],3,result)
    def test_bad_starter_caught(self):
        task=self.tasks["repair_null"]
        result=evaluate(task,self.cases[task["id"]],"evo",task["starter"]["evo"],trusted_local=True)
        self.assertLess(result["passed"],result["total"])
    def test_file_shape(self):
        with self.assertRaises(ValueError):check_files(self.tasks["module_invoice"],"evo",{"main.evo":"solve(x)=x"})
        with tempfile.TemporaryDirectory() as d:
            path=Path(d);(path/"main.evo").write_text("solve(x)=x")
            self.assertEqual(read_candidate(path,self.tasks["size"],"evo"),{"main.evo":"solve(x)=x"})

if __name__=="__main__":unittest.main()
