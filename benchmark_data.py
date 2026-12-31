"""Measure JSON-output statistics/frequency tasks in four executable languages."""
import argparse
import contextlib
import io
import json
import shutil
import sqlite3
import subprocess
from pathlib import Path
import evo

ENCODINGS=("o200k_base","cl100k_base")
# Shared literal data; SQL receives equivalent one-column VALUES tables.
# Format: name, operation, data, optional predicate, optional projection,
# SQL projection (if different), expected JSON result. Small, safe-domain inputs.
CASES=(
    ("integers","stats",[1,2,3,4],None,None,None,{"count":4,"sum":10,"min":1,"max":4,"mean":2.5}),
    ("decimals","stats",[1.5,-2.5,4.0],None,None,None,{"count":3,"sum":3,"min":-2.5,"max":4,"mean":1}),
    ("guarded","stats",[-3,2,4,0],"it>0",("it*2","it*2","it*2"),"x*2",{"count":2,"sum":12,"min":4,"max":8,"mean":6}),
    ("empty_stats","stats",[],None,None,None,{"count":0,"sum":0,"min":None,"max":None,"mean":None}),
    ("words","freq",["a","b","a","c"],None,None,None,{"a":2,"b":1,"c":1}),
    ("parity","freq",[1,2,3,4,6],None,("str(it%2)","str(it%2)","String(it%2)"),"CAST(x%2 AS TEXT)",{"1":2,"0":3}),
    ("guarded_freq","freq",[1,2,3,4,6],"it>1",("str(it%2)","str(it%2)","String(it%2)"),"CAST(x%2 AS TEXT)",{"0":3,"1":1}),
    ("empty_freq","freq",[],None,None,None,{}),
)
ALIASES={"stats":("stats","stat","summary","describe"),"freq":("freq","hist","tally","counts","countBy")}

def sql_literal(value):
    return "'"+value.replace("'","''")+"'" if isinstance(value,str) else repr(value)

def sources(case):
    name,op,data,pred,projection,sql_projection,expected=case
    literal=json.dumps(data,ensure_ascii=False,separators=(",",":"))
    source=f"xs={literal}\n"
    if projection:
        expr=projection[0]+(" if "+pred if pred else "")
        ex=f"xs.{op}({expr})"
    else:
        ex=f"xs.{op}" if not pred else f"xs.{op}(it if {pred})"
    evo_source=source+f"print json.stringify({ex})\n"
    py="import json\n"+("from collections import Counter\n" if op=="freq" else "")+source
    js=f"const xs={literal};\n"
    var="xs"
    if projection or pred:
        py+=f"v=[{projection[1] if projection else 'it'} for it in xs"+(f" if {pred}" if pred else "")+"]\n"
        js+="const v=xs"+(f".filter(it=>{pred})" if pred else "")+(f".map(it=>{projection[2]})" if projection else "")+";\n"
        var="v"
    if op=="stats":
        py+=f"n=len({var});s=sum({var})\nprint(json.dumps(dict(count=n,sum=s,min=min({var},default=None),max=max({var},default=None),mean=s/n if n else None)))\n"
        js+=f"const n={var}.length,s={var}.reduce((a,b)=>a+b,0);\nconsole.log(JSON.stringify({{count:n,sum:s,min:n?Math.min(...{var}):null,max:n?Math.max(...{var}):null,mean:n?s/n:null}}))\n"
    else:
        py+=f"print(json.dumps(Counter({var})))\n"
        js+=f"const f=Object.create(null);for(const k of {var})f[k]=(f[k]??0)+1;\nconsole.log(JSON.stringify(f))\n"
    values="VALUES "+",".join(f"({sql_literal(x)})" for x in data) if data else "SELECT NULL WHERE 0"
    sql=f"WITH d(x) AS ({values})"
    if pred or projection:
        sql+=f", v(x) AS (SELECT {sql_projection or 'x'} FROM d"+(" WHERE "+pred.replace("it","x") if pred else "")+")"
        table="v"
    else:
        table="d"
    if op=="stats":
        sql+=f" SELECT json_object('count',count(*),'sum',coalesce(sum(x),0),'min',min(x),'max',max(x),'mean',avg(x)) FROM {table};\n"
    else:
        sql+=f" SELECT json_group_object(x,n) FROM (SELECT x,count(*) n FROM {table} GROUP BY x);\n"
    return {"EVO":evo_source,"Python":py,"JavaScript":js,"SQLite":sql}

def execute(language,source,node):
    if language=="JavaScript":
        if not node:return None
        return subprocess.run([node,"-e",source],capture_output=True,text=True,check=True,timeout=10).stdout
    if language=="SQLite":
        with sqlite3.connect(":memory:") as conn:
            return conn.execute(source).fetchone()[0]
    with contextlib.redirect_stdout(io.StringIO()) as out:
        if language=="EVO":evo.run(source)
        else:exec(compile(source,"<reference>","exec"),{})
    return out.getvalue()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("evo_data_results.json"))
    args=parser.parse_args()
    import tiktoken
    encs={n:tiktoken.get_encoding(n) for n in ENCODINGS}
    node=shutil.which("node")
    rows=[]
    alternatives={op:{a:dict.fromkeys(ENCODINGS,0) for a in names} for op,names in ALIASES.items()}
    for case in CASES:
        name,op,*_,expected=case
        row={"case":name,"operation":op,"expected":expected,"languages":{}}
        programs=sources(case)
        for language,source in programs.items():
            output=execute(language,source,node)
            if output is not None and json.loads(output)!=expected:
                raise AssertionError(f"{name}: {language} produced {output!r}, want {expected!r}")
            row["languages"][language]={"source":source,"validated":output is not None,
                "tokens":{n:len(enc.encode_ordinary(source)) for n,enc in encs.items()}}
        for alias in ALIASES[op]:
            source=programs["EVO"].replace("."+op,"."+alias,1)
            for n,enc in encs.items():alternatives[op][alias][n]+=len(enc.encode_ordinary(source))
        rows.append(row)
    totals={language:{n:sum(r["languages"][language]["tokens"][n] for r in rows) for n in ENCODINGS} for language in rows[0]["languages"]}
    result={"description":"Eight complete JSON-output programs; SQLite SQL is executed using Python's sqlite3 driver, which is not included in SQL token counts. JSON numeric representation, object order and whitespace are normalized. Numeric fixtures are deliberately small and exactly representable; other languages need not match EVO's exact accumulator on large or cancellation-sensitive inputs. Noncanonical aliases are lexical only. No model-generation, repair or execution speed claims.",
            "tiktoken_version":tiktoken.__version__,"sqlite_version":sqlite3.sqlite_version,
            "node_version":subprocess.check_output([node,"--version"],text=True).strip() if node else None,
            "cases":rows,"totals":totals,"lexical_candidates":alternatives}
    args.out.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({"totals":totals,"lexical_candidates":alternatives,
        "validated_programs":sum(r["languages"][l]["validated"] for r in rows for l in totals)},indent=2))

if __name__=="__main__":main()
