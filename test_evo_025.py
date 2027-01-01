"""Regression tests for the opt-in task-text guide (no live model calls)."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import evo
from evo_bench import context, selective
from evo_bench.runner import load_suite,render_prompt
from evo_bench.trials import make_plan,validate_plan

class SelectiveGuideTests(unittest.TestCase):
    def test_feature_families_and_dependencies(self):
        cases=[
            ("Find a moving median of measurements in a window.",{"collections","statistics","sequences"},"math"),
            ("Join text fragments with a delimiter.",{"text"},"text_json"),
            ("Translate a rectangular array into a transposed matrix.",{"collections","vectors"},"math"),
            ("Parse CSV records from a file.",{"serialization","files"},"text_json"),
            ("Check a function's typed contracts and exceptions.",{"contracts"},"general"),
            ("Find the union of two sets.",{"collections","sets"},"data"),
            ("Compute the modular exponent of a number.",{"numbers"},"math"),
            ("Compute the result.",{"modules","collections"},"modules")
        ]
        for prompt,required,category in cases:
            with self.subTest(prompt=prompt):
                cards,fallback=selective.select(prompt,category,"function")
                self.assertIsNone(fallback)
                self.assertTrue(required<=set(cards))
        cards,_=selective.select("Join text fragments with a delimiter.","text_json","function")
        self.assertNotIn("vectors",cards)
        self.assertNotIn("numbers",cards)
        self.assertNotIn("modules",cards)

    def test_conservative_fallback(self):
        for prompt,category,mode in [
            ("Repair the code.","repair","repair"),
            ("Calculate a number.","data","repair"),
            ("Perform the operation.","general","function"),
            ("Compute a network request.","general","function"),
            ("Compute the result.","unrecognized","function"),
            ("","data","function"),
            ("x"*8193,"general","function"),
            ("Parse JSON files and use typed contracts to process vectors and prime sequences.","general","project")
        ]:
            with self.subTest(prompt=prompt[:50]):
                cards,reason=selective.select(prompt,category,mode)
                self.assertEqual(cards,())
                self.assertIsNotNone(reason)
                self.assertEqual(selective.render(prompt,category,mode),context.guide("compact"))

    def test_public_metadata_only(self):
        t={"category":"data","mode":"function","prompt":"Return unique items of a collection.","id":"one"}
        altered={**t,"id":"another","cases":"SECRET CASES","reference":"SECRET ANSWERS"}
        with patch("evo_bench.runner.load_suite",side_effect=AssertionError("must not read corpus")):
            a=context.guide("selective",t["category"],task=t)
            b=context.guide("selective",altered["category"],task=altered)
        self.assertEqual(a,b)
        self.assertNotIn("SECRET",a)
        self.assertEqual(a,selective.render(t["prompt"],t["category"],t["mode"]))

    def test_frozen_plan_and_python_control(self):
        manifest,tasks,_,_=load_suite()
        kwargs=dict(provider="fixture",model="dummy",task_ids=["rotate_left","repair_null"],repeats=1,repair_style="focused")
        a=make_plan(manifest,tasks,guide_style="adaptive",**kwargs)
        b=make_plan(manifest,tasks,guide_style="selective",**kwargs)
        self.assertNotEqual(a["plan_id"],b["plan_id"])
        self.assertEqual(a["trials"][0]["id"],b["trials"][0]["id"])
        for task in kwargs["task_ids"]:
            self.assertEqual(a["prompts"][task+"/python"],b["prompts"][task+"/python"])
        self.assertEqual(a["repair_prompts"],b["repair_prompts"])
        validate_plan(b)
        for t in b["trials"]:
            self.assertEqual(b["prompts"][t["prompt_key"]]["text"],render_prompt(tasks[t["task"]],t["language"],guide="selective" if t["language"]=="evo" else False))

    def test_executable_operations_in_cards(self):
        examples=[
            ("collections","print [2,3].sum(it*it)","13"),
            ("statistics","print median([2,4,8]),[1,2].stats[\"count\"]","4.0 2"),
            ("sequences","print json.stringify(runs([1,3,2],(a,b)=>a<b))","[[1,3],[2]]"),
            ("sets",r"print json.stringify([1,2,3]\[2,4])","[1,3]"),
            ("numbers","print apply(pow,[3,4,5]),base(17,2)","1 10001"),
            ("vectors","print [2,3]@[4,5],dist2([0,0],[1,2])","23 5"),
            ("text",'print occurs("aaaa","aa"),reverse("ab")',"2 ba"),
            ("serialization",'print json.stringify(json.parse("[1,2]"))',"[1,2]"),
            ("contracts","fn int f(int x)=>x\nprint f(9)","9"),
        ]
        for name,src,expected in examples:
            with self.subTest(card=name),contextlib.redirect_stdout(io.StringIO()) as out:
                evo.run(src,profile="data")
                if src.startswith("print json"):self.assertEqual(json.loads(out.getvalue()),json.loads(expected))
                else:self.assertEqual(out.getvalue().strip(),expected)
    def test_cli(self):
        root=Path(__file__).resolve().parent
        cmd=[sys.executable,str(root/"evo.py"),"guide","--style","selective"]
        self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
        prompt="Find the dot product of two vectors."
        result=subprocess.run(cmd+["--task",prompt],capture_output=True,check=True,text=True)
        self.assertEqual(result.stdout,selective.render(prompt,"general","function"))
    def test_measured_reduction(self):
        try:import tiktoken
        except ImportError:self.skipTest("tiktoken optional")
        results=context.measure()
        for row in results["encodings"].values():
            self.assertLess(row["totals"]["selective"],row["totals"]["adaptive"])
            self.assertEqual(row["totals"]["selective"],sum(x["selective"] for x in row["tasks"].values()))
        self.assertEqual(len(results["selective_trace"]),100)
        self.assertEqual(sum(r["fallback"] is not None for r in results["selective_trace"].values()),10)

if __name__=="__main__":unittest.main()
