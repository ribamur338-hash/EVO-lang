"""Text and compiler work-reuse regression tests."""
import csv
import json
import random
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import evo
import evo_optimize as opt
import evo_runtime as rt
from benchmark_text_035 import old_optimize

class TextCompilerTests(unittest.TestCase):
    def test_regex_whole_matches(self):
        for text in ("","á😀abc123 abc456","ab\ncd","aaa","a\x00b"):
            for pattern in ("","a*",".","[a-z]+","(a)?","(a)(b)?","(?=a)","(?:a|b)","(?m)^","(?i)A","(?P<x>a)"):
                self.assertEqual(rt.rx.scan(text,pattern),[m.group(0) for m in re.finditer(pattern,text)])
                for rep in ("","X","\\","\\1","\\g<x>","\\n","\\x","$1","á😀","\n","\\\\tail","\x00"):
                    self.assertEqual(rt.rx.replace(text,pattern,rep),re.sub(pattern,lambda m:rep,text))
        with self.assertRaises(rt.EvoError):rt.rx.scan("a","[")
        with self.assertRaises(rt.EvoError):rt.rx.replace("a","a",1)
    def test_csv_stream_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"f.csv"
            for text,sep in [("\ufeffname;note\r\nAna;\"a; b\r\nc\"\r\nLuis;\"say \"\"hi\"\"\"\r\n",";"),
                            ("\ufeff\ufeffa\r\n1\r\n",","),("\ufeff",","),("a,b\r1,2\r",","),
                            ("a,b\n\n1,2\n",","),("a\r\n\"\"\r\n",",")]:
                p.write_bytes(text.encode("utf-8"))
                self.assertEqual(rt.csv.read(p,sep),rt.csv.parse(text,sep))
            for text in ("a,b\n1","a,a\n1,2","a,b\n1,\"bad"):
                p.write_text(text)
                with self.assertRaises(rt.EvoError):rt.csv.read(p)
            p.write_bytes(b"a\n\xff")
            with self.assertRaises(UnicodeError):rt.csv.read(p)
            rows=[{"a":"text","b":"é","c":True,"d":1.5,"e":None}]
            value=rt.csv.stringify(rows);p.write_text("unchanged")
            with self.assertRaises(rt.EvoError):rt.csv.write(p,[{"a":[]}])
            self.assertEqual(p.read_text(),"unchanged")
            rt.csv.write(p,rows)
            self.assertEqual(p.read_bytes(),value.encode())
    def test_lex_cache_preserves_locations(self):
        cache={}
        src="x=1\n# comment\nprint x\nprint x\n"
        with patch.object(evo,"lex",wraps=evo.lex) as call:
            c=evo.Compiler(src,_lex_cache=cache);code=c.compile()
            self.assertEqual(call.call_count,3)
            c2=evo.Compiler("\n"+src,_lex_cache=cache);self.assertEqual(c2.compile(),code)
            self.assertEqual(call.call_count,4)
        self.assertEqual(c2.source_lines,[i+1 for i in c.source_lines])
        for n in (1,3):
            with self.assertRaisesRegex(evo.EvoSyntax,f"Line {n}, column"):
                evo.Compiler("\n"*(n-1)+"x=€",_lex_cache=cache)
        with self.assertRaisesRegex(evo.EvoSyntax,"Line 3: incomplete expression"):
            evo.Compiler("\n\nx=1+",_lex_cache=cache).compile()
        evo.Compiler("\n".join(f"x={i}" for i in range(1100)),_lex_cache=cache)
        self.assertLessEqual(len(cache),1024)
    def test_optimizer_same_budget_and_result(self):
        # Same deterministic score as the old implementation; real tokenizer
        # comparison is in the executable benchmark.
        def score(s):return {n:len(s) for n in opt.ENCODINGS}
        for src in ("xs = [ 1, 2 ]\n"+"print sum ( xs ), len ( xs )\n"*5,
                    "import absent as a\nfn f ( x ) => ( x + 1 )\n",
                    "assert ( 1 + 2 ) == 3\nthrows (1/0)\n",
                    'print "é # abc" # unchanged\r\n'):
            for budget in (1,17,100):
                expected=old_optimize(src,counter=score,max_checks=budget)
                with patch.object(opt,"token_counter",return_value=score):
                    actual=opt.optimize(src,max_checks=budget)
                self.assertEqual(actual,expected)
                self.assertEqual(opt.fingerprint(actual["source"]),opt.fingerprint(src))
    def test_optimizer_custom_counter_calls(self):
        src="x = 0\nprint ( x )\n"
        traces=[]
        for fn in (old_optimize,opt.optimize):
            calls=[]
            def score(s):
                calls.append(s)
                return {n:len(s) for n in opt.ENCODINGS}
            fn(src,counter=score,max_checks=100);traces.append(calls)
        self.assertEqual(*traces)

if __name__=="__main__":unittest.main()
