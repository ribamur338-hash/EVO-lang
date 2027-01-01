"""Public dynamic-programming extension benchmark, not model usage."""
import argparse
import contextlib
import io
import json
import platform
import random
import shutil
import subprocess
from pathlib import Path
import evo
import evo_runtime as rt
from benchmark_algorithm_runtime import sample

# Full solve(x) source with library imports. Valid shared-domain inputs only.
EVO={name:f"solve(x)=apply({name},x)" for name in ("comb","perm","lcs","editdist","subsetsum","knapsack")}
EVO["lis"]="solve(x)=lis(x)"
EVO["memo"]="f(n)=n<0?0:(n==0?1:f(n-1)+f(n-3))\nf=memo(f,null)\nsolve(x)=f(x)"
PYTHON={
    "comb":"from math import comb\ndef solve(x):return comb(*x)",
    "perm":"from math import perm\ndef solve(x):return perm(*x)",
    "memo":"from functools import cache\n@cache\ndef f(n):return 0 if n<0 else 1 if n==0 else f(n-1)+f(n-3)\ndef solve(x):return f(x)",
    "lis":"""from bisect import bisect_left
def solve(x):
 a=[]
 for v in x:
  i=bisect_left(a,v)
  if i==len(a):a.append(v)
  else:a[i]=v
 return len(a)""",
    "lcs":"""def solve(x):
 a,b=x
 r=[0]*(len(b)+1)
 for u in a:
  d=0
  for j,v in enumerate(b,1):
   t=r[j];r[j]=d+1 if u==v else max(r[j-1],t);d=t
 return r[-1]""",
    "editdist":"""def solve(x):
 a,b=x
 r=list(range(len(b)+1))
 for i,u in enumerate(a,1):
  d=r[0];r[0]=i
  for j,v in enumerate(b,1):
   t=r[j];r[j]=min(d+(u!=v),t+1,r[j-1]+1);d=t
 return r[-1]""",
    "subsetsum":"""def solve(x):
 a,t=x
 d=1
 for v in a:
  if v<=t:d=(d|(d<<v))&((1<<(t+1))-1)
 return bool(d>>t&1)""",
    "knapsack":"""def solve(x):
 a,c=x
 d=[0]*(c+1)
 for w,v in a:
  for i in range(c,w-1,-1):d[i]=max(d[i],d[i-w]+v)
 return d[-1]""",
}
JS={
    "comb":"function solve([n,k]){if(k>n)return 0;let a=1;for(let i=1;i<=k;i++)a=a*(n-i+1)/i;return a}",
    "perm":"function solve([n,k]){if(k>n)return 0;let a=1;for(let i=0;i<k;i++)a*=n-i;return a}",
    "memo":"""let m=new Map();
function f(n){if(n<0)return 0;if(n===0)return 1;if(!m.has(n))m.set(n,f(n-1)+f(n-3));return m.get(n)}
function solve(x){return f(x)}""",
    "lis":"""function solve(x){let a=[];for(let v of x){let l=0,r=a.length;while(l<r){let m=(l+r)>>1;if(a[m]<v)l=m+1;else r=m}a[l]=v}return a.length}""",
    "lcs":"""function solve([a,b]){a=Array.from(a);b=Array.from(b);let r=Array(b.length+1).fill(0);
for(let u of a){let d=0;for(let j=1;j<=b.length;j++){let t=r[j];r[j]=u===b[j-1]?d+1:Math.max(r[j-1],t);d=t}}return r.at(-1)}""",
    "editdist":"""function solve([a,b]){a=Array.from(a);b=Array.from(b);let r=Array.from({length:b.length+1},(_,i)=>i);
for(let i=1;i<=a.length;i++){let d=r[0];r[0]=i;for(let j=1;j<=b.length;j++){let t=r[j];r[j]=Math.min(d+(a[i-1]!==b[j-1]),t+1,r[j-1]+1);d=t}}return r.at(-1)}""",
    "subsetsum":"""function solve([a,t]){let d=1n,T=BigInt(t),mask=(1n<<(T+1n))-1n;
for(let v of a)if(v<=t)d=(d|(d<<BigInt(v)))&mask;return Boolean((d>>T)&1n)}""",
    "knapsack":"""function solve([a,c]){let d=Array(c+1).fill(0);
for(let [w,v] of a)for(let i=c;i>=w;i--)d[i]=Math.max(d[i],d[i-w]+v);return d.at(-1)}""",
}
CASES={
    "comb":[([5,2],10),([0,0],1),([4,6],0),([20,10],184756),([15,1],15)],
    "perm":[([5,2],20),([0,0],1),([4,6],0),([8,8],40320),([15,1],15)],
    "memo":[(0,1),(1,1),(3,2),(6,6),(10,28)],
    "lis":[([],0),([3,1,2],2),([2,2,2],1),([4,3,2,1],1),([-2,-1,2,0,3],4)],
    "lcs":[(["abc","ac"],2),(["","abc"],0),(["AGGTAB","GXTXAYB"],4),(["a😀b","😀b"],2),(["ab","ba"],1)],
    "editdist":[(["kitten","sitting"],3),(["","abc"],3),(["cat","cat"],0),(["ab","ba"],2),(["😀a","😀b"],1)],
    "subsetsum":[([[3,5,7],8],True),([[2],4],False),([[],0],True),([[0,5],4],False),([[6,10,14],16],True)],
    "knapsack":[([[[2,3],[3,4],[4,5]],5],7),([[],0],0),([[[0,5],[0,6],[1,9]],0],11),([[[4,9],[5,11]],3],0),([[[2,5],[2,5],[3,8]],4],10)],
}

def sources(tokens):
    encs={}
    if tokens:
        import tiktoken
        encs={n:tiktoken.get_encoding(n) for n in ("o200k_base","cl100k_base")}
    node=shutil.which("node")
    rows={}
    for name,cases in CASES.items():
        es=EVO[name];ps=PYTHON[name];js=JS[name];ns={};exec(ps,ns)
        for x,want in cases:
            stream=io.StringIO()
            with contextlib.redirect_stdout(stream):
                evo.run(es+"\nprint json.stringify(solve(json.parse("+json.dumps(json.dumps(x))+")))",profile="data")
            assert json.loads(stream.getvalue())==want,(name,x,"EVO")
            assert ns["solve"](x)==want,(name,x,"Python")
        if node:
            script=js+"\nconst xs=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(JSON.stringify(xs.map(solve)))"
            result=subprocess.run([node,"-e",script],input=json.dumps([x for x,_ in cases]),text=True,capture_output=True,check=True)
            assert json.loads(result.stdout)==[want for _,want in cases],(name,"JS")
        refs={"evo":es,"python":ps,"javascript":js}
        rows[name]={"cases":len(cases),"executed":["evo","python"]+(["javascript"] if node else []),
            "sources":refs,"tokens":{n:{k:len(e.encode_ordinary(s)) for k,s in refs.items()} for n,e in encs.items()}}
    return rows

def boolean_subset(xs,t):
    row=[False]*(t+1);row[0]=True
    for v in xs:
        for i in range(t,v-1,-1):
            row[i]=row[i] or row[i-v]
        if row[t]:return True
    return row[t]

def naive_ways(n):
    return 0 if n<0 else 1 if n==0 else naive_ways(n-1)+naive_ways(n-3)

def memo_ways(n):
    def f(i):return 0 if i<0 else 1 if i==0 else cached(i-1)+cached(i-3)
    cached=rt.memo(f,None)
    return cached(n)

def runtime():
    rng=random.Random(30)
    a="".join(rng.choices("abcd",k=700));b="".join(rng.choices("abcd",k=700))
    xs=[rng.randrange(100,501) for _ in range(120)]
    items=[[rng.randrange(1,11)*40,rng.randrange(1,100)] for _ in range(90)]
    refs={}
    for name in ("lcs","editdist","knapsack","subsetsum"):
        ns={};exec(PYTHON[name],ns);refs[name]=ns["solve"]
    cases={
        "lcs_700_rolling_row":(lambda:refs["lcs"]([a,b]),lambda:rt.lcs(a,b)),
        "editdist_700_rolling_row":(lambda:refs["editdist"]([a,b]),lambda:rt.editdist(a,b)),
        "subset_120_boolean_row":(lambda:boolean_subset(xs,12000),lambda:rt.subsetsum(xs,12000)),
        "subset_120_bitset":(lambda:refs["subsetsum"]([xs,12000]),lambda:rt.subsetsum(xs,12000)),
        "knapsack_90_capacity_4000_scaled":(lambda:refs["knapsack"]([items,4000]),lambda:rt.knapsack(items,4000)),
        "memo_cold_25_naive":(lambda:naive_ways(25),lambda:memo_ways(25)),
    }
    out={}
    for k,(old,new) in cases.items():
        assert old()==new(),k
        out[k]={"equal":True,"baseline":sample(old,5),"evo":sample(new,5)}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--tokens",action="store_true");p.add_argument("--out",type=Path);args=p.parse_args()
    rows=sources(args.tokens)
    totals={n:{k:sum(r["tokens"][n][k] for r in rows.values()) for k in ("evo","python","javascript")} for n in ("o200k_base","cl100k_base")} if args.tokens else {}
    out={"kind":"public_development_dynamic_extension_not_independent_or_model_usage","python":platform.python_version(),"machine":platform.machine(),
         "cases_per_language":sum(r["cases"] for r in rows.values()),"source_tasks":rows,"source_totals":totals,"runtime":runtime()}
    if args.out:args.out.write_text(json.dumps(out,indent=2)+"\n")
    print(json.dumps({k:v for k,v in out.items() if k!="source_tasks"},indent=2))
if __name__=="__main__":main()
