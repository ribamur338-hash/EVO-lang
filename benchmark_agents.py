"""Reproducible same-tokenizer function snippets for AI-oriented languages.

EVO/Python are executed; ilo, toke and AILANG are syntax-based lexical
references until their runtimes are provisioned. Do not rank full language
performance or model correctness from this sample.
"""
import argparse
import contextlib
import io
import json
from pathlib import Path
import evo

ENCODINGS=("o200k_base","cl100k_base")
CASES=("square","add","total")
# Same identifiers, compact typed function declarations; module declarations
# and invocation harness excluded. AILANG's foldl import is counted.
SOURCES={
    "EVO":("fn int square(int x)=>x*x","fn int add(int a,int b)=>a+b","fn int total(list xs)=>xs.sum"),
    "ilo":("square x:n>n;*x x","add a:n b:n>n;+a b","total xs:L n>n;sum xs"),
    "toke":("f=square(x:i64):i64{<x*x;};","f=add(a:i64;b:i64):i64{<a+b;};","f=total(xs:@i64):i64{let acc=mut.0;lp(let i=0;i<xs.len;i=i+1){acc=acc+xs.get(i);};<acc;};"),
    "AILANG":("pure func square(x:int)->int=x*x","pure func add(a:int,b:int)->int=a+b",
              "import std/list (foldl)\n"+r"pure func total(xs:[int])->int=foldl(\a x. a+x,0,xs)"),
    "Python":("def square(x:int)->int:return x*x","def add(a:int,b:int)->int:return a+b","def total(xs:list[int])->int:return sum(xs)"),
}
REFERENCES={
    "ilo":["https://ilo-lang.ai/docs/guide/types-and-functions/","https://ilo-lang.ai/docs/builtins/numbers/"],
    "toke":["https://www.tokelang.dev/docs/learn/02-modules-functions/","https://tokelang.dev/docs/learn/01-why-toke","https://www.tokelang.dev/docs/spec/toke-spec-v0.4"],
    "AILANG":["https://ailang.sunholo.com/docs/reference/limitations","https://ailang.sunholo.com/docs/reference/stdlib"],
}
TESTS={"square":[([7],49),([-3],9),([0],0)],"add":[([4,5],9),([-4,5],1),([0,0],0)],"total":[([[1,2,3]],6),([[]],0),([[-2,5]],3)]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("evo_agents_results.json"))
    args=parser.parse_args()
    import tiktoken
    enc={n:tiktoken.get_encoding(n) for n in ENCODINGS}
    totals={};rows=[]
    for language,sources in SOURCES.items():
        totals[language]=dict.fromkeys(ENCODINGS,0)
        for case,source in zip(CASES,sources):
            tokens={n:len(e.encode(source)) for n,e in enc.items()}
            for n,v in tokens.items():totals[language][n]+=v
            results=[]
            for inputs,expected in TESTS[case]:
                if language=="EVO":
                    call=case+"("+",".join(json.dumps(x) for x in inputs)+")"
                    with contextlib.redirect_stdout(io.StringIO()) as out:evo.run(source+"\nprint "+call)
                    actual=json.loads(out.getvalue())
                elif language=="Python":
                    scope={};exec(source,scope);actual=scope[case](*inputs)
                else:continue
                assert actual==expected,(language,case,inputs,actual)
                results.append(dict(inputs=inputs,expected=expected,actual=actual))
            rows.append(dict(language=language,case=case,source=source,tokens=tokens,
                             verification="executed" if results else "lexical_only",tests=results))
    report=dict(method="function snippets; same tokenizers; no invocation or module declaration",
                totals=totals,source_references=REFERENCES,cases=rows,
                executed_cases=sum(len(r["tests"]) for r in rows),
                caveat="Shared small-integer input domain; types/verification guarantees differ. No external runtime execution or model generation.")
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(totals,indent=2));print(f"{report['executed_cases']} EVO/Python runtime cases matched; other languages lexical only.")
if __name__=="__main__":main()
