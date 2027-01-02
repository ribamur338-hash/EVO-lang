"""Lean context and compile/stream regressions."""
import contextlib
import io
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import evo
from evo_stream import Stream
from evo_validate import validate
from evo_bench import context,lean,selective,campaign,repair_compare
from evo_bench.runner import load_suite,render_prompt
from evo_bench.trials import make_plan,validate_plan
from evo_bench.repair_context import repair_text

class OriginalStream(Stream):
    """Previous 0.30 behavior: re-lex all committed source at every check."""
    def _checkpoint(self,part):
        try:evo.Compiler(self.committed).compile()
        except evo.EvoIncomplete as exc:
            return dict(line=self.line,status="pending",expected=exc.kind,header_line=exc.line,header_indent=exc.indent)
        except (evo.EvoSyntax,RecursionError):
            result=validate(self.committed);self.failed=True
            return dict(line=self.line,status="invalid",errors=result["errors"])
        return dict(line=self.line,status="complete")

class CompilerContextTests(unittest.TestCase):
    def test_stream_equivalence(self):
        samples=["x=0\nfor i in 4:\n    x+=i\nprint x\n",
                 "# comment\r\nif true:\r\n    print 1\r\nelse:\r\n    print 2",
                 "try:\n    print 1/0\ncatch e:\n    print e\nfinally:\n    print 3\n",
                 "x=1\n\nif false:\n    print 0\nprint $\n",
                 "x=1\nprint json.read(\"secret\")\n",
                 "if true:\n\tprint 2\n",
                 "print (1+2\n",
                 "# blank\n\n  \n",
                 "f(x)=x*2\nprint f(2)"]
        rng=random.Random(31)
        for data in (False,True):
            for source in samples:
                for _ in range(5):
                    a,b=Stream(data=data),OriginalStream(data=data)
                    i=0
                    while i<len(source) and not a.failed:
                        step=rng.randrange(1,9);chunk=source[i:i+step];i+=step
                        self.assertEqual(a.feed(chunk),b.feed(chunk))
                    self.assertEqual(a.finish(),b.finish())

    def test_once_lexed(self):
        s=Stream()
        src="x=0\n"+"x+=1\n"*50
        with patch("evo.lex",wraps=evo.lex) as call:
            events=s.feed(src)
            self.assertEqual(call.call_count,51)
        self.assertTrue(all(e["status"]=="complete" for e in events))
        self.assertEqual(s.finish()["status"],"complete")

    def test_compiled_execution_and_diagnostics(self):
        real_compile=compile
        with patch("builtins.compile",wraps=real_compile) as calls:
            c,ns=evo._execute("f(x)=x+1\ny=f(3)","demo.evo")
        self.assertEqual(ns["y"],4)
        self.assertEqual(sum(call.args[1:3]==("demo.evo","exec") for call in calls.call_args_list if len(call.args)>=3),1)
        self.assertEqual(c._execution_code.co_filename,"demo.evo")
        with self.assertRaises(ZeroDivisionError) as err:evo.run("x=2\nprint x/0","demo.evo")
        self.assertEqual(err.exception._evo_source_line,2)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/"lib.evo").write_text("f(x)=x+2")
            compiler,ns=evo._execute("import lib as m\ny=m.f(3)",root/"main.evo")
            self.assertEqual(ns["y"],5)
            self.assertIsNone(compiler._execution_code)
        self.assertEqual(evo._execute("x=7","demo.evo",profile="data")[1]["x"],7)

    def test_lean_coverage_and_cli(self):
        self.assertEqual(lean.TEXT.keys(),selective.CARDS.keys())
        for prompt,cat,mode in [("Shortest path in directed graph.","algorithms","function"),
                                ("Find longest common subsequence.","algorithms","function"),
                                ("Parse CSV records.","text_json","function")]:
            cards,reason=selective.select(prompt,cat,mode)
            self.assertIsNone(reason)
            self.assertEqual(context.guide("lean",cat,task={"prompt":prompt,"mode":mode}),lean.CORE+"".join(lean.TEXT[c] for c in cards))
        self.assertEqual(lean.render("Network sockets.","general","function"),context.guide("compact"))
        self.assertEqual(lean.render("Unknown","general","repair"),lean.CORE+"".join(lean.TEXT.values()))
        result=subprocess.run([sys.executable,"evo.py","guide","--style","lean","--task","Compute the sum of a list."],capture_output=True,check=True,text=True)
        self.assertEqual(result.stdout,lean.render("Compute the sum of a list.","general","function"))

    def test_lean_retry_frozen(self):
        man,tasks,_,_=load_suite()
        kwargs=dict(provider="openai",model="dummy",task_ids=["repair_null","size"],repeats=1,max_attempts=3,guide_style="lean")
        old=make_plan(man,tasks,repair_style="escalating",**kwargs)
        new=make_plan(man,tasks,repair_style="lean-escalating",**kwargs)
        validate_plan(new)
        self.assertEqual(old["prompts"],new["prompts"])
        for t in new["trials"]:
            key=t["prompt_key"];a,b=old["retry_contexts"][key],new["retry_contexts"][key]
            self.assertEqual(a["broad"],b["broad"])
            self.assertEqual(a["starter_sha256"],b["starter_sha256"])
            if t["language"]=="python":self.assertEqual(a,b)
            candidate=tasks[t["task"]].get("starter",{}).get(t["language"],{"main.evo":"solve(x)=0"})
            previous={"record":{"verdict":"fail","attempt":1},"result":{"candidate":candidate}}
            with patch("evo_bench.lean.render",side_effect=AssertionError("do not rerender")):
                first=repair_text(new,t,previous)
                self.assertTrue(first.startswith(b["lean"]["text"]))
                previous["record"]["attempt"]=2
                self.assertEqual(repair_text(new,t,previous),repair_text(old,t,previous))
                previous["record"]={"verdict":"timeout","attempt":1}
                self.assertEqual(repair_text(new,t,previous),repair_text(old,t,previous))
        with tempfile.TemporaryDirectory() as d:
            reports=[]
            for plan in (old,new):
                root=Path(d)/plan["repair_style"];meta=campaign.init(root,plan,"sha256:"+"a"*64)
                reports.append(campaign.report(root,meta))
            self.assertEqual(repair_compare.compare(reports)["comparisons"][0]["paired_final"]["evo"]["pending"],2)

    def test_token_reduction(self):
        try:import tiktoken
        except ImportError:self.skipTest("tiktoken optional")
        r=context.measure()
        for row in r["encodings"].values():
            self.assertLess(row["totals"]["lean"],row["totals"]["selective"])
            self.assertTrue(all(x["lean"]<=x["selective"] for x in row["tasks"].values()))

if __name__=="__main__":unittest.main()
