"""Measure equivalent indexed writes and complete multi-file programs."""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parent
ENCODINGS=("o200k_base","cl100k_base")
# Shared JSON domain: existing nonnegative list indexes, string map keys and small integers.
MUTATIONS=[
 ("replace", "x=[1,2]\nx[1]=7", "let x=[1,2];x[1]=7;", [1,7]),
 ("increment", "x=[1,2]\nx[0]++", "let x=[1,2];x[0]++;", [2,2]),
 ("decrement", "x=[1,2]\nx[1]--", "let x=[1,2];x[1]--;", [1,1]),
 ("map_insert", 'x={"a":1}\nx["b"]=2', 'let x={"a":1};x["b"]=2;', {"a":1,"b":2}),
 ("nested", 'x={"a":[1,2]}\nx["a"][1]*=3', 'let x={"a":[1,2]};x["a"][1]*=3;', {"a":[1,6]}),
]
MODULES=[
 ("function", 12,
  {"main.evo":"import helper\nprint helper.double(6)\n","helper.evo":"fn double(x)=>x*2\n"},
  {"main.py":"import helper\nprint(helper.double(6))\n","helper.py":"def double(x):return x*2\n"},
  {"main.cjs":"const h=require('./helper.cjs');console.log(h.double(6))\n","helper.cjs":"exports.double=x=>x*2;\n"}),
 ("alias", 15,
  {"main.evo":"import helper as h\nprint h.add(5)\n","helper.evo":"n=10\nfn add(x)=>x+n\n"},
  {"main.py":"import helper as h\nprint(h.add(5))\n","helper.py":"n=10\ndef add(x):return x+n\n"},
  {"main.cjs":"const h=require('./helper.cjs');console.log(h.add(5))\n","helper.cjs":"const n=10;exports.add=x=>x+n;\n"}),
 ("dependency", 9,
  {"main.evo":"import helper\nprint helper.calc(4)\n","helper.evo":"import base\nfn calc(x)=>base.double(x)+1\n","base.evo":"fn double(x)=>x*2\n"},
  {"main.py":"import helper\nprint(helper.calc(4))\n","helper.py":"import base\ndef calc(x):return base.double(x)+1\n","base.py":"def double(x):return x*2\n"},
  {"main.cjs":"const h=require('./helper.cjs');console.log(h.calc(4))\n","helper.cjs":"const b=require('./base.cjs');exports.calc=x=>b.double(x)+1;\n","base.cjs":"exports.double=x=>x*2;\n"}),
]
def programs():
    for name,e,js,expected in MUTATIONS:
        py=e.replace("++","+=1").replace("--","-=1")
        yield "mutations",name,expected,[
            {"main.evo":e+"\nprint json.stringify(x)\n"},
            {"main.py":"import json\n"+py+"\nprint(json.dumps(x))\n"},
            {"main.cjs":js+"console.log(JSON.stringify(x))\n"}]
    for name,expected,*files in MODULES:yield "modules",name,expected,files

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("evo_modules_results.json"))
    args=parser.parse_args()
    import tiktoken
    enc={n:tiktoken.get_encoding(n) for n in ENCODINGS}
    commands={"EVO":[sys.executable,str(ROOT/"evo.py"),"run","main.evo"],
              "Python":[sys.executable,"main.py"],
              "JavaScript":[shutil.which("node"),"main.cjs"]}
    totals={g:{l:dict.fromkeys(ENCODINGS,0) for l in commands} for g in ("mutations","modules")}
    rows=[]
    for group,name,expected,files in programs():
        for language,source in zip(commands,files):
            tokens={n:sum(len(e.encode(s)) for s in source.values()) for n,e in enc.items()}
            for n,v in tokens.items():totals[group][language][n]+=v
            correct=None
            if commands[language][0]:
                with tempfile.TemporaryDirectory() as d:
                    for file,body in source.items():Path(d,file).write_text(body,encoding="utf-8")
                    p=subprocess.run(commands[language],cwd=d,capture_output=True,text=True,timeout=10)
                    assert p.returncode==0,(language,name,p.stderr)
                    correct=json.loads(p.stdout)==expected
                    assert correct,(language,name,p.stdout,expected)
            rows.append(dict(group=group,case=name,language=language,files=source,tokens=tokens,correct=correct))
    variants=["import helper","use helper","import helper as h","use helper as h","xs[i]++","xs[i]+=1","inc(xs,i)"]
    lexical={s:{n:len(e.encode(s)) for n,e in enc.items()} for s in variants}
    report=dict(totals=totals,lexical_only=lexical,executions=sum(r["correct"] is not None for r in rows),cases=rows)
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="cases"},indent=2))
if __name__=="__main__":main()
