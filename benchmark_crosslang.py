"""Function-snippet comparison. Python/Node/EVO execute; Julia/Rust lexical only.

Same solve name and shared small-integer input domain. Invocation harness
excluded equally, types/overflow/empty behavior outside the domain may differ.
"""
import argparse
import contextlib
import io
import json
import shutil
import subprocess
from pathlib import Path
import evo
from evo_optimize import optimize,token_counter,ENCODINGS

CASES={
    "positive_sum":(
        "fn solve(xs)=>xs.sum(it if it>0)",
        "def solve(xs):return sum(x for x in xs if x>0)",
        "const solve=xs=>xs.reduce((a,x)=>a+(x>0?x:0),0)",
        "solve(xs)=sum(filter(>(0),xs))",
        "fn solve(xs:&[i64])->i64{xs.iter().copied().filter(|&x|x>0).sum()}",
        [([],0),([-2,0,3,7],10),([-3,-1],0),([2,2],4)]),
    "square_sum":(
        "fn solve(xs)=>xs.sum(it*it)",
        "def solve(xs):return sum(x*x for x in xs)",
        "const solve=xs=>xs.reduce((a,x)=>a+x*x,0)",
        "solve(xs)=sum(abs2,xs)",
        "fn solve(xs:&[i64])->i64{xs.iter().map(|x|x*x).sum()}",
        [([],0),([-2,3],13),([0],0),([1,1,1],3)]),
    "positive_count":(
        "fn solve(xs)=>xs.count(it>0)",
        "def solve(xs):return sum(x>0 for x in xs)",
        "const solve=xs=>xs.filter(x=>x>0).length",
        "solve(xs)=count(>(0),xs)",
        "fn solve(xs:&[i64])->usize{xs.iter().filter(|&&x|x>0).count()}",
        [([],0),([-1,0,2,3],2),([-4],0),([5,5],2)]),
    "clamp":(
        "fn solve(x)=>clamp(x,0,10)",
        "def solve(x):return min(10,max(0,x))",
        "const solve=x=>Math.min(10,Math.max(0,x))",
        "solve(x)=clamp(x,0,10)",
        "fn solve(x:i64)->i64{x.clamp(0,10)}",
        [(-5,0),(0,0),(6,6),(15,10)]),
    "length":(
        "fn solve(xs)=>xs.len",
        "def solve(xs):return len(xs)",
        "const solve=xs=>xs.length",
        "solve(xs)=length(xs)",
        "fn solve(xs:&[i64])->usize{xs.len()}",
        [([],0),([1],1),([1,2,3],3),([0,0],2)])
}
LANGUAGES=("EVO","Python","JavaScript","Julia","Rust")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=Path("evo_crosslang_results.json"))
    args=p.parse_args()
    count=token_counter()
    node=shutil.which("node")
    rows=[];totals={n:dict.fromkeys(ENCODINGS,0) for n in LANGUAGES}
    for case,(*sources,tests) in CASES.items():
        for lang,src in zip(LANGUAGES,sources):
            if lang=="EVO":src=optimize(src,counter=count)["source"]
            tokens=count(src)
            for k,v in tokens.items():totals[lang][k]+=v
            results=[]
            for x,expected in tests:
                if lang=="EVO":
                    with contextlib.redirect_stdout(io.StringIO()) as out:evo.run(src+"\nprint json.stringify(solve("+json.dumps(x)+"))")
                    actual=json.loads(out.getvalue())
                elif lang=="Python":
                    ns={};exec(src,ns);actual=ns["solve"](x)
                elif lang=="JavaScript" and node:
                    run=subprocess.run([node,"-e",src+";console.log(JSON.stringify(solve("+json.dumps(x)+")))"],check=True,capture_output=True,text=True,timeout=5)
                    actual=json.loads(run.stdout)
                else:continue
                assert type(actual)==type(expected) and actual==expected,(case,lang,x,actual)
                results.append(dict(input=x,expected=expected,actual=actual))
            rows.append(dict(case=case,language=lang,source=src,tokens=tokens,verification="executed" if results else "lexical_only",tests=results))
    executed={n:sum(len(r["tests"]) for r in rows if r["language"]==n) for n in LANGUAGES}
    args.out.write_text(json.dumps(dict(totals=totals,executed_cases=executed,rows=rows,
        caveat="Five hand-authored function snippets, shared small-integer domain; no harness or model generation. Julia and Rust not executed. Type guarantees differ. Token counts are not a full language ranking."),indent=2)+"\n")
    print(json.dumps(dict(totals=totals,executed_cases=executed),indent=2))
if __name__=="__main__":main()
