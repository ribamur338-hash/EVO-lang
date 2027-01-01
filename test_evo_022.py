import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from evo_bench import context,guide_compare,campaign
from evo_bench.runner import load_suite,render_prompt
from evo_bench.trials import make_plan,validate_plan
import evo

class GuideTests(unittest.TestCase):
    def setUp(self):
        self.manifest,self.tasks,self.cases,self.refs=load_suite()
    def test_styles(self):
        for t in self.tasks.values():
            base=render_prompt(t,"evo")
            self.assertEqual(render_prompt(t,"evo",guide=True),render_prompt(t,"evo",guide="quick"))
            self.assertEqual(render_prompt(t,"python",guide="compact"),render_prompt(t,"python"))
            for style in context.STYLES:
                prompt=render_prompt(t,"evo",guide=style)
                self.assertTrue(prompt.startswith(base.rstrip("\n")+"\nLanguage reference:\n"))
                self.assertEqual(prompt.count("Language reference:"),1)
                self.assertIn("sandbox",prompt.lower())
        with self.assertRaises(ValueError):context.guide("adaptive","unknown")
    def test_category_only(self):
        a,b=[t for t in self.tasks.values() if t["category"]=="data"][:2]
        self.assertEqual(context.guide("adaptive",a["category"]),context.guide("adaptive",b["category"]))
        self.assertNotIn("## Modules",context.guide("adaptive","data"))
        self.assertIn("## Modules",context.guide("adaptive","modules"))
    def test_plan_frozen(self):
        plans=[make_plan(self.manifest,self.tasks,provider="openai",model="fixture",task_ids=["size"],repeats=1,guide_style=s) for s in context.STYLES]
        self.assertEqual(len({p["plan_id"] for p in plans}),len(context.STYLES))
        self.assertEqual(len({p["prompts"]["size/python"]["sha256"] for p in plans}),1)
        for p in plans:validate_plan(p)
    def test_examples(self):
        examples=[
            ("print (null??5),(0??5),(1/0!?7)","5 0 7\n"),
            ("f(x,y=3)=x+y\nprint f(4)","7\n"),
            ("print [1,2,3].sum(it*it if it>1)","13\n"),
            ("print json.stringify(scan([2,4,8],0,(a,v)=>a+v))","[2,6,14]\n"),
            ("print base(-31,16),isprime(11),gcd(-6,9)","-1f true 3\n"),
            ("print [1,2]@[3,4]","11\n"),
            ('print reverse("hello"),"abcabc".split("abc").len-1',"olleh 2\n"),
            ("fn int f(int x,num y=2)=>x\nprint f(5)","5\n"),
        ]
        for source,expected in examples:
            with self.subTest(source=source),contextlib.redirect_stdout(io.StringIO()) as out:
                evo.run(source)
                # JSON encoder may include insignificant spaces.
                if source.startswith("print json"):self.assertEqual(json.loads(out.getvalue()),json.loads(expected))
                else:self.assertEqual(out.getvalue(),expected)
    def test_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            reports=[]
            for style in ("quick","compact"):
                p=make_plan(self.manifest,self.tasks,provider="openai",model="fixture",task_ids=["size"],repeats=1,guide_style=style)
                root=Path(tmp)/style;meta=campaign.init(root,p,"sha256:"+"a"*64)
                reports.append(campaign.report(root,meta))
            r=guide_compare.compare(reports)
            self.assertEqual(r["comparisons"][0]["paired_final"]["evo"]["pending"],1)
            with self.assertRaises(ValueError):guide_compare.compare([reports[0],reports[0]])
    def test_token_measurement(self):
        try:import tiktoken
        except ImportError:self.skipTest("tiktoken optional")
        results=context.measure()
        for row in results["encodings"].values():
            self.assertLess(row["totals"]["adaptive"],row["totals"]["compact"])
            self.assertLess(row["totals"]["compact"],row["totals"]["quick"])
            for k,v in row["totals"].items():self.assertEqual(v,sum(x[k] for x in row["categories"].values()))

if __name__=="__main__":unittest.main()
