"""Compare complete solve functions on a small exact shared integer domain."""
import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from evo_bench.runner import evaluate

# C++17 and JS Number: restrict values and intermediate products to safe
# integers. EVO/Python also support larger integers, not tested here.
SOURCES={
 "product":{
  "evo":"solve(x)=prod(x)",
  "python":"from math import prod\ndef solve(x):return prod(x)",
  "javascript":"function solve(x){return x.reduce((a,b)=>a*b,1)}",
  "cpp":"#include <numeric>\n#include <vector>\n#include <functional>\nlong long solve(const std::vector<long long>& x){return std::accumulate(x.begin(),x.end(),1LL,std::multiplies<>{});}"},
 "binary":{
  "evo":"solve(x)=base(x,2)",
  "python":"def solve(x):return format(x,'b')",
  "javascript":"function solve(x){return x.toString(2)}",
  "cpp":"#include <string>\n#include <algorithm>\nstd::string solve(long long x){if(!x)return \"0\";bool neg=x<0;if(neg)x=-x;std::string s;while(x){s+=char('0'+x%2);x/=2;}if(neg)s+='-';std::reverse(s.begin(),s.end());return s;}"},
 "distance":{
  "evo":"solve(x)=apply(dist2,x)",
  "python":"def solve(x):return sum((a-b)**2 for a,b in zip(*x))",
  "javascript":"function solve([a,b]){return a.reduce((s,v,i)=>s+(v-b[i])**2,0)}",
  "cpp":"#include <vector>\n#include <cstddef>\nlong long solve(const std::vector<std::vector<long long>>& x){long long s=0;for(std::size_t i=0;i<x[0].size();++i){auto d=x[0][i]-x[1][i];s+=d*d;}return s;}"}
}
CASES={
 "product":[([],1),([2,3,-4],-24),([2,0,-8],0),([-1,-1],1),([1000,1000,1000],10**9)],
 "binary":[(0,"0"),(1,"1"),(-10,"-1010"),(1024,"10000000000"),(12345,"11000000111001")],
 "distance":[([[],[]],0),([[1,2],[3,4]],8),([[-3,4],[0,0]],25),([[1000],[-1000]],4000000),([[2,-2],[2,-2]],0)]
}

def cpp_cases(name,src,cases):
    compiler=shutil.which("g++")
    if not compiler:return None
    def literal(x):
        return "{"+",".join(literal(v) for v in x)+"}" if isinstance(x,list) else str(x)
    body=[]
    for x,_ in cases:
        expr="solve("+literal(x)+")"
        if name=="binary":expr="std::quoted("+expr+")"
        body.append("std::cout<<"+expr+"<<'\\n';")
    # size_t is explicitly brought into namespace before solve definitions.
    harness="#include <iostream>\n#include <iomanip>\n#include <cstddef>\nusing std::size_t;\n"+src+"\nint main(){"+ "".join(body)+"}"
    with tempfile.TemporaryDirectory() as d:
        path=Path(d);(path/"main.cpp").write_text(harness)
        subprocess.run([compiler,"-std=c++17","-O2",str(path/"main.cpp"),"-o",str(path/"run")],check=True,capture_output=True,timeout=30)
        p=subprocess.run([str(path/"run")],check=True,capture_output=True,text=True,timeout=5)
        got=[json.loads(line) for line in p.stdout.splitlines()]
        return len(got)==len(cases) and all(v==expected for v,(_,expected) in zip(got,cases))

def main():
    import tiktoken
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path);a=p.parse_args()
    langs={"evo":".evo","python":".py","javascript":".js","cpp":".cpp"}
    enc={n:tiktoken.get_encoding(n) for n in ("o200k_base","cl100k_base")}
    output={"kind":"public_shared_domain_source_comparison_not_model_usage","tokenizer_version":tiktoken.__version__,"tasks":{},"totals":{}}
    for name,sources in SOURCES.items():
        rows={}
        for lang,src in sources.items():
            cases=CASES[name]
            if lang=="cpp":ok=cpp_cases(name,src,cases)
            elif lang=="javascript" and not shutil.which("node"):ok=None
            else:
                r=evaluate({"id":name,"category":"math","mode":"function"},[{"input":x,"expected":y} for x,y in cases],lang,{"main"+langs[lang]:src},trusted_local=True)
                ok=r["passed"]==len(cases)
            if ok is False:raise AssertionError((name,lang))
            rows[lang]={"source":src,"executed":ok is not None,"passed":len(cases) if ok else None,"tokens":{n:len(e.encode_ordinary(src)) for n,e in enc.items()}}
        output["tasks"][name]=rows
    for lang in langs:
        rows=[r[lang] for r in output["tasks"].values()]
        output["totals"][lang]={"cases_passed":sum(r["passed"] for r in rows) if all(r["executed"] for r in rows) else None,"tokens":{n:sum(r["tokens"][n] for r in rows) for n in enc}}
    if a.out:a.out.write_text(json.dumps(output,indent=2)+"\n")
    print(json.dumps(output["totals"],indent=2))
if __name__=="__main__":main()
