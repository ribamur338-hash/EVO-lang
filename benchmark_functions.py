"""Equivalent complete-program comparison of callbacks, defaults and utilities."""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
ENCODINGS=("o200k_base","cl100k_base")
# Each entry includes all executable code (including Python imports for JSON/reduce).
# Shared domain: small integers, finite lists, pure callbacks except where noted.
CASES=[
 ("functions","callback",12,
  "fn apply(f,x)=>f(x)\nprint apply(x=>x*3,4)",
  "def apply(f,x):return f(x)\nprint(apply(lambda x:x*3,4))",
  "const apply=(f,x)=>f(x);console.log(apply(x=>x*3,4))"),
 ("functions","closure",15,
  "fn scale(n)=>x=>x*n\nf=scale(3)\nprint f(5)",
  "def scale(n):return lambda x:x*n\nf=scale(3)\nprint(f(5))",
  "const scale=n=>x=>x*n,f=scale(3);console.log(f(5))"),
 ("functions","default",7,
  "fn add(x,n=2)=>x+n\nprint add(5)",
  "def add(x,n=2):return x+n\nprint(add(5))",
  "const add=(x,n=2)=>x+n;console.log(add(5))"),
 ("functions","default_override",9,
  "fn add(x,n=2)=>x+n\nprint add(5,4)",
  "def add(x,n=2):return x+n\nprint(add(5,4))",
  "const add=(x,n=2)=>x+n;console.log(add(5,4))"),
 ("utilities","fold_product",24,
  "print fold([1,2,3,4],1,(a,x)=>a*x)",
  "from functools import reduce\nprint(reduce(lambda a,x:a*x,[1,2,3,4],1))",
  "console.log([1,2,3,4].reduce((a,x)=>a*x,1))"),
 ("utilities","fold_order",4,
  "print fold([1,2,3],10,(a,x)=>a-x)",
  "from functools import reduce\nprint(reduce(lambda a,x:a-x,[1,2,3],10))",
  "console.log([1,2,3].reduce((a,x)=>a-x,10))"),
 ("utilities","fold_empty",5,
  "print fold([],5,(a,x)=>a+x)",
  "from functools import reduce\nprint(reduce(lambda a,x:a+x,[],5))",
  "console.log([].reduce((a,x)=>a+x,5))"),
 ("utilities","chunks_tail",[[1,2],[3,4],[5]],
  "xs=[1,2,3,4,5]\nprint json.stringify(chunks(xs,2))",
  "import json\nxs=[1,2,3,4,5]\nprint(json.dumps([xs[i:i+2] for i in range(0,len(xs),2)]))",
  "const xs=[1,2,3,4,5];console.log(JSON.stringify(Array.from({length:Math.ceil(xs.length/2)},(_,i)=>xs.slice(i*2,i*2+2))))"),
 ("utilities","chunks_empty",[],
  "xs=[]\nprint json.stringify(chunks(xs,3))",
  "import json\nxs=[]\nprint(json.dumps([xs[i:i+3] for i in range(0,len(xs),3)]))",
  "const xs=[];console.log(JSON.stringify(Array.from({length:Math.ceil(xs.length/3)},(_,i)=>xs.slice(i*3,i*3+3))))"),
 ("utilities","partition",[[2,4],[3,1]],
  "xs=[3,2,1,4]\nprint json.stringify(partition(xs,x=>x%2==0))",
  "import json\nxs=[3,2,1,4]\na,b=[],[]\nfor x in xs:(a if x%2==0 else b).append(x)\nprint(json.dumps([a,b]))",
  "const xs=[3,2,1,4],a=[],b=[];for(const x of xs)(x%2===0?a:b).push(x);console.log(JSON.stringify([a,b]))"),
 ("utilities","partition_empty",[[],[]],
  "xs=[]\nprint json.stringify(partition(xs,x=>x>0))",
  "import json\nxs=[]\na,b=[],[]\nfor x in xs:(a if x>0 else b).append(x)\nprint(json.dumps([a,b]))",
  "const xs=[],a=[],b=[];for(const x of xs)(x>0?a:b).push(x);console.log(JSON.stringify([a,b]))"),
 ("utilities","clamp",10,
  "x=20\nprint clamp(x,0,10)",
  "x=20\nprint(min(max(x,0),10))",
  "const x=20;console.log(Math.min(Math.max(x,0),10))"),
]
VARIANTS=("x=>x*2","fn(x)=>x*2","lambda x:x*2","(a,x)=>a+x","fn(a,x)=>a+x","lambda a,x:a+x",
 "fold(xs,0,(a,x)=>a+x)","xs.fold(0,(a,x)=>a+x)","reduce(xs,0,(a,x)=>a+x)","xs.reduce(0,(a,x)=>a+x)",
 "chunks(xs,3)","xs.chunks(3)","chunk(xs,3)","xs.chunk(3)","clamp(x,0,10)","min(max(x,0),10)",
 "fn f(x,n=1)=>x+n","fn f(x,n:1)=>x+n","partition(xs,x=>x>0)","xs.partition(x=>x>0)","split(xs,x=>x>0)")
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("evo_functions_results.json"))
    args=parser.parse_args()
    import tiktoken
    enc={n:tiktoken.get_encoding(n) for n in ENCODINGS}
    runtimes={"EVO":[sys.executable,str(ROOT/"evo.py"),"run","main.evo"],
              "Python":[sys.executable,"main.py"],
              "JavaScript":[shutil.which("node"),"main.cjs"]}
    totals={g:{l:dict.fromkeys(ENCODINGS,0) for l in runtimes} for g in ("functions","utilities")}
    rows=[]
    for group,name,expected,*sources in CASES:
        for language,source in zip(runtimes,sources):
            source+="\n"
            tokens={n:len(e.encode(source)) for n,e in enc.items()}
            for n,v in tokens.items():totals[group][language][n]+=v
            correct=None
            cmd=runtimes[language]
            if cmd[0]:
                with tempfile.TemporaryDirectory() as d:
                    Path(d,cmd[-1]).write_text(source,encoding="utf-8")
                    p=subprocess.run(cmd,cwd=d,capture_output=True,text=True,timeout=10)
                    assert p.returncode==0,(language,name,p.stderr)
                    correct=json.loads(p.stdout)==expected
                    assert correct,(language,name,p.stdout,expected)
            rows.append(dict(group=group,case=name,language=language,source=source,tokens=tokens,correct=correct))
    lexical={s:{n:len(e.encode(s)) for n,e in enc.items()} for s in VARIANTS}
    report=dict(totals=totals,lexical_only=lexical,executions=sum(r["correct"] is not None for r in rows),cases=rows)
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="cases"},indent=2))
if __name__=="__main__":main()
