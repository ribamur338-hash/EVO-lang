"""Measure runtime type contracts, nonexecuting diagnostics, and lexical candidates."""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import evo
ROOT=Path(__file__).resolve().parent
ENCODINGS=("o200k_base","cl100k_base")
# Shared domain: small integers, strings, bools and plain lists. Python/JS
# use explicit runtime guards, not annotations that the runtime ignores.
CONTRACTS={
 "add":("fn int add(int x,int y=2)=>x+y",
        "def add(x,y=2):\n if type(x)is not int or type(y)is not int:raise TypeError()\n return x+y",
        "function add(x,y=2){if(!Number.isInteger(x)||!Number.isInteger(y))throw new TypeError();return x+y}"),
 "label":('fn str label(str x)=>"id:"+x',
          'def label(x):\n if type(x)is not str:raise TypeError()\n return "id:"+x',
          'function label(x){if(typeof x!=="string")throw new TypeError();return "id:"+x}'),
 "identity":("fn int identity(x)=>x",
             "def identity(x):\n if type(x)is not int:raise TypeError()\n return x",
             "function identity(x){if(!Number.isInteger(x))throw new TypeError();return x}"),
 "only":("fn list only(list x)=>x",
         "def only(x):\n if type(x)is not list:raise TypeError()\n return x",
         "function only(x){if(!Array.isArray(x))throw new TypeError();return x}"),
}
# The return guards for add/label/only are redundant on these domains once
# argument guards pass. Identity explicitly validates a return contract.
CASES=[
 ("default","add",[3],5,True),("override","add",[3,4],7,True),
 ("wrong_int","add",["3"],None,False),("bool_not_int","add",[True],None,False),
 ("text","label",["tea"],"id:tea",True),("wrong_text","label",[4],None,False),
 ("return_ok","identity",[6],6,True),("return_wrong","identity",["6"],None,False),
 ("list_ok","only",[[1,2]],[1,2],True),("list_wrong","only",[1],None,False),
]
VARIANTS=("fn add(a,b)=>a+b","fn add(a:int,b:int)->int=>a+b","fn add(a:int,b:int):int=>a+b",
 "fn int add(int a,int b)=>a+b","fn add(int a,int b)->int=>a+b","fn add(a:i,b:i)->i=>a+b",
 "def add(a:int,b:int)->int:return a+b","fn scale(x:num,n:int=2)->num=>x*n",
 "fn num scale(num x,int n=2)=>x*n","fn f(x:int)=>x+1","fn f(int x)=>x+1",
 "fn int f(x)=>x+1","fn f(x)->int=>x+1")
LINT_CASES=[
 ("argument",'fn int f(int x)=>x\na="bad"\nprint f(a)',["E101"]),
 ("arity",'fn int f(int x)=>x\nf()',["E102"]),
 ("return",'fn str f()=>1',["E103"]),
 ("default",'fn f(int x="bad")=>x',["E104"]),
 ("addition",'x=1\nprint x+"x"',["E105"]),
 ("implicit_return",'fn int f():\n    a=1',["E103"]),
 ("valid",'fn int f(int x)=>x\nx=1+2\nprint f(x)',[]),
 ("dynamic",'fn int f(int x)=>x\nprint f(json.parse("1"))',[]),
 ("recovery",'fn int f(int x)=>x\nprint f("bad")!?0',[]),
 ("branch",'fn int f(int x)=>x\na="bad"\nif true:\n    a=1\nprint f(a)',[]),
]
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("evo_types_results.json"))
    args=parser.parse_args()
    import tiktoken
    enc={n:tiktoken.get_encoding(n) for n in ENCODINGS}
    def count(s):return {n:len(e.encode(s)) for n,e in enc.items()}
    commands={"EVO":[sys.executable,str(ROOT/"evo.py"),"run","main.evo"],
              "Python":[sys.executable,"main.py"],
              "JavaScript":[shutil.which("node"),"main.cjs"]}
    totals={l:dict.fromkeys(ENCODINGS,0) for l in commands}
    rows=[]
    for name,fn,values,expected,success in CASES:
        json_args=",".join(json.dumps(v,separators=(",",":")) for v in values)
        py_args=",".join(repr(v) for v in values)
        e,p,j=CONTRACTS[fn]
        sources=[e+f"\nprint json.stringify({fn}({json_args}))\n",
                 f"import json\n{p}\nprint(json.dumps({fn}({py_args})))\n",
                 j+f"\nconsole.log(JSON.stringify({fn}({json_args})))\n"]
        for (language,cmd),source in zip(commands.items(),sources):
            tokens=count(source)
            for n,v in tokens.items():totals[language][n]+=v
            correct=None
            if cmd[0]:
                with tempfile.TemporaryDirectory() as d:
                    Path(d,cmd[-1]).write_text(source,encoding="utf-8")
                    proc=subprocess.run(cmd,cwd=d,capture_output=True,text=True,timeout=10)
                    correct=(proc.returncode==0 and json.loads(proc.stdout)==expected) if success else (proc.returncode!=0 and not proc.stdout and ("expected" if language=="EVO" else "TypeError") in proc.stderr)
                    assert correct,(language,name,proc.stdout,proc.stderr)
            rows.append(dict(case=name,language=language,source=source,tokens=tokens,correct=correct,expected_success=success))
    lint=[]
    for name,source,codes in LINT_CASES:
        actual=evo.lint_source(source,"main.evo")
        assert [d["code"] for d in actual]==codes,(name,actual,codes)
        plain="\n".join(f"{d['file']}:{d['line']} {d['code']}: {d['message']}" for d in actual)
        compact=json.dumps(actual,separators=(",",":"))
        lint.append(dict(case=name,source=source,diagnostics=actual,plain_tokens=count(plain),json_tokens=count(compact)))
    report=dict(totals=totals,lexical_only={s:count(s) for s in VARIANTS},
                executions=sum(r["correct"] is not None for r in rows),cases=rows,lint_cases=lint)
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k not in ("cases","lint_cases")},indent=2))
    print(f"{len(lint)} static diagnostic cases matched.")
if __name__=="__main__":main()
