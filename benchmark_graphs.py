"""Public graph extension benchmark; trusted references, not model usage."""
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

# Complete solve(x) source files, including necessary imports.
PYTHON={
    "bfs":"""def solve(x):
 g,s=x
 q=[s];seen={s}
 for u in q:
  for v in g.get(u,[]):
   if v not in seen:seen.add(v);q.append(v)
 return q""",
    "dfs":"""def solve(x):
 g,s=x
 seen=set();out=[]
 def visit(u):
  if u in seen:return
  seen.add(u);out.append(u)
  for v in g.get(u,[]):visit(v)
 visit(s)
 return out""",
    "hops":"""def solve(x):
 g,s=x
 d={s:0};q=[s]
 for u in q:
  for v in g.get(u,[]):
   if v not in d:d[v]=d[u]+1;q.append(v)
 return d""",
    "shortpath":"""def solve(x):
 g,s,t=x
 q=[[s]];seen={s}
 for p in q:
  u=p[-1]
  if u==t:return p
  for v in g.get(u,[]):
   if v not in seen:seen.add(v);q.append(p+[v])
 return None""",
    "dijkstra":"""from heapq import heappush,heappop
from itertools import count
def solve(x):
 g,s=x
 d={s:0};c=count();q=[(0,next(c),s)]
 while q:
  a,_,u=heappop(q)
  if a!=d[u]:continue
  for v,w in g.get(u,[]):
   b=a+w
   if v not in d or b<d[v]:d[v]=b;heappush(q,(b,next(c),v))
 return d""",
    "toposort":"""def solve(g):
 d=dict.fromkeys(g,0)
 for vs in g.values():
  for v in vs:d[v]=d.get(v,0)+1
 q=[v for v in d if d[v]==0]
 for u in q:
  for v in g.get(u,[]):
   d[v]-=1
   if d[v]==0:q.append(v)
 if len(q)!=len(d):raise ValueError("cycle")
 return q""",
}

JS={
    "bfs":"""function solve([g,s]){
let q=[s],seen=new Set(q);
for(let u of q)for(let v of g[u]??[])if(!seen.has(v)){seen.add(v);q.push(v)}
return q}""",
    "dfs":"""function solve([g,s]){
let seen=new Set(),out=[];
function visit(u){if(seen.has(u))return;seen.add(u);out.push(u);for(let v of g[u]??[])visit(v)}
visit(s);return out}""",
    "hops":"""function solve([g,s]){
let d=new Map([[s,0]]),q=[s];
for(let u of q)for(let v of g[u]??[])if(!d.has(v)){d.set(v,d.get(u)+1);q.push(v)}
return Object.fromEntries(d)}""",
    "shortpath":"""function solve([g,s,t]){
let q=[[s]],seen=new Set([s]);
for(let p of q){let u=p.at(-1);if(u===t)return p;for(let v of g[u]??[])if(!seen.has(v)){seen.add(v);q.push([...p,v])}}
return null}""",
    "dijkstra":"""function solve([g,s]){
let d=new Map([[s,0]]),done=new Set();
while(true){let u=null,b=Infinity;for(let [v,c] of d)if(!done.has(v)&&c<b){u=v;b=c}
if(u===null)break;done.add(u);for(let [v,w] of g[u]??[])if(b+w<(d.get(v)??Infinity))d.set(v,b+w)}
return Object.fromEntries(d)}""",
    "toposort":"""function solve(g){
let d=new Map(Object.keys(g).map(v=>[v,0]));
for(let vs of Object.values(g))for(let v of vs)d.set(v,(d.get(v)??0)+1);
let q=[...d.keys()].filter(v=>d.get(v)===0);
for(let u of q)for(let v of g[u]??[]){d.set(v,d.get(v)-1);if(d.get(v)===0)q.push(v)}
if(q.length!==d.size)throw Error("cycle");return q}""",
}

def fixtures():
    g={"a":["b","c","b"],"b":["d"],"c":["a","d"],"z":[]}
    return {
        "bfs":[([g,"a"],["a","b","c","d"]),([{},"s"],["s"]),([g,"d"],["d"]),([g,"z"],["z"]),([{"a":["a"]},"a"],["a"])],
        "dfs":[([g,"a"],["a","b","d","c"]),([{},"s"],["s"]),([g,"d"],["d"]),([g,"z"],["z"]),([{"a":["a"]},"a"],["a"])],
        "hops":[([g,"a"],{"a":0,"b":1,"c":1,"d":2}),([{},"s"],{"s":0}),([g,"d"],{"d":0}),([g,"z"],{"z":0}),([{"a":["a"]},"a"],{"a":0})],
        "shortpath":[([g,"a","d"],["a","b","d"]),([{},"a","b"],None),([g,"d","d"],["d"]),([g,"a","z"],None),([g,"c","b"],["c","a","b"])],
        "dijkstra":[([{"a":[["b",5],["c",1]],"c":[["b",1]]},"a"],{"a":0,"b":2,"c":1}),([{},"s"],{"s":0}),([{"a":[["a",0],["b",0]]},"a"],{"a":0,"b":0}),([{"a":[["b",2],["b",1]],"z":[]},"a"],{"a":0,"b":1}),([{"a":[["b",9007199254740991]]},"a"],{"a":0,"b":9007199254740991})],
        "toposort":[({"a":["c"],"b":["c"],"d":[]},["a","b","d","c"]),({},[]),({"a":["b","b"]},["a","b"]),({"a":[],"b":[]},["a","b"]),({"a":["b"],"b":["c"],"d":["c"]},["a","d","b","c"])],
    }

def sources(tokens):
    encs={}
    if tokens:
        import tiktoken
        encs={n:tiktoken.get_encoding(n) for n in ("o200k_base","cl100k_base")}
    node=shutil.which("node")
    rows={}
    for name,cases in fixtures().items():
        es=f"solve(x)=apply({name},x)" if name!="toposort" else "solve(x)=toposort(x)"
        ps=PYTHON[name];js=JS[name];ns={};exec(ps,ns)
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

def naive_bfs(g,s):
    q=[s];seen={s};out=[]
    while q:
        u=q.pop(0);out.append(u)
        for v in g.get(u,()):
            if v not in seen:seen.add(v);q.append(v)
    return out

def indexed_bfs(g,s):
    q=[s];seen={s}
    for u in q:
        for v in g.get(u,()):
            if v not in seen:seen.add(v);q.append(v)
    return q

def dense_dijkstra(g,s):
    d={s:0};done=set()
    while True:
        u=min((v for v in d if v not in done),key=d.get,default=None)
        if u is None:return d
        done.add(u)
        for v,w in g.get(u,()):
            a=d[u]+w
            if v not in d or a<d[v]:d[v]=a

def runtime():
    g={0:list(range(1,40001))}
    n=1600
    w={i:[[j,(j-i)%7] for j in range(i+1,min(n,i+8))] for i in range(n)}
    cases={
        "bfs_star_40k_list_pop":(lambda:naive_bfs(g,0),lambda:rt.bfs(g,0)),
        "bfs_star_40k_indexed_list":(lambda:indexed_bfs(g,0),lambda:rt.bfs(g,0)),
        "dijkstra_sparse_1600_dense_scan":(lambda:dense_dijkstra(w,0),lambda:rt.dijkstra(w,0)),
    }
    out={}
    for k,(a,b) in cases.items():
        assert a()==b(),k
        out[k]={"equal":True,"baseline":sample(a,5),"evo":sample(b,5)}
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--tokens",action="store_true");p.add_argument("--out",type=Path);args=p.parse_args()
    rows=sources(args.tokens)
    totals={n:{k:sum(r["tokens"][n][k] for r in rows.values()) for k in ("evo","python","javascript")} for n in ("o200k_base","cl100k_base")} if args.tokens else {}
    out={"kind":"public_development_graph_extension_not_independent_or_model_usage","python":platform.python_version(),"machine":platform.machine(),
         "cases_per_language":sum(r["cases"] for r in rows.values()),"source_tasks":rows,"source_totals":totals,"runtime":runtime()}
    if args.out:args.out.write_text(json.dumps(out,indent=2)+"\n")
    print(json.dumps({k:v for k,v in out.items() if k!="source_tasks"},indent=2))
if __name__=="__main__":main()
