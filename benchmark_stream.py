"""Measure compact null-default syntax, line checkpoints and multi-colon repair."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import evo
from evo_stream import Stream
from evo_syntaxfix import plan
from evo_optimize import token_counter,ENCODINGS

# Same identifiers and named function snippets, shared JSON values only.
FUNCTIONS={
    "default":("solve(x,y)=x??y","solve(x,y)=x!=null?x:y","def solve(x,y):return x if x is not None else y","const solve=(x,y)=>x??y"),
    "chain":("solve(x,y,z)=x??y??z","solve(x,y,z)=x!=null?x:(y!=null?y:z)","def solve(x,y,z):return x if x is not None else y if y is not None else z","const solve=(x,y,z)=>x??y??z"),
    "map_value":('solve(m)=m.get("x")??0','solve(m)=m.get("x")!=null?m.get("x"):0','def solve(m):return m.get("x") if m.get("x") is not None else 0','const solve=m=>m.x??0'),
}
CASES={
    "default":[([None,9],9),([0,9],0),([False,9],False),(["",9],""),([[],9],[]),([{},9],{}),([None,None],None)],
    "chain":[([None,None,5],5),([0,1,2],0),([None,False,3],False),([None,None,None],None)],
    "map_value":[([{}],0),([{"x":None}],0),([{"x":False}],False),([{"x":4}],4),([{"x":""}],""),([{"x":[]}],[])],
}
LANGUAGES=("EVO_0.17","EVO_0.16_style","Python","JavaScript")
STREAMS={
    "function":(["fn f(x):\n","    return x??0\n","print f(null)"],["pending","complete"],"complete"),
    "nested":(["if true:\n    if false:\n","        print 0\n","    else:\n        print 2\n"],["pending","pending","complete","pending","complete"],"complete"),
    "try":(["try:\n    print 1\n","catch:\n    print 2\n"],["pending","pending","pending","complete"],"complete"),
    "split":(["print 1?","?2\nprint ","3"],["complete"],"complete"),
    "invalid":(["print 1\nprint 1+\nprint 2"],["complete","invalid"],"invalid"),
    "unfinished":(["while false:\n"],["pending"],"invalid"),
    "policy":(['print open("x")\n'],["complete"],"invalid"),
    "bad_scope":(["return 1\n"],["invalid"],"invalid"),
}
REPAIRS=[
    ("two","if true\n    print 1\nelse\n    print 2",2,"1\n"),
    ("three","if true\n    print 1\nelse\n    print 2\nwhile false\n    print 3",3,"1\n"),
    ("nested","fn f(x)\n    if x\n        return 2\n    else\n        return 3\nprint f(true)",3,"2\n"),
    ("limit","if true\n    print 1\nelse\n    print 2",1,None),
    ("policy",'if true\n    print open("x")\nelse\n    print 2',3,None),
    ("bad_expr","if true\n    print (\nelse\n    print 2",3,None),
]
def run(src):
    with contextlib.redirect_stdout(io.StringIO()) as out:evo.run(src,profile="data")
    return out.getvalue()
def literal(x):return json.dumps(x,ensure_ascii=False,separators=(",",":"))
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("evo_stream_results.json"))
    args=parser.parse_args()
    count=token_counter();node=shutil.which("node")
    rows=[];totals={n:dict.fromkeys(ENCODINGS,0) for n in LANGUAGES}
    executed=dict.fromkeys(LANGUAGES,0)
    for case,sources in FUNCTIONS.items():
        for lang,src in zip(LANGUAGES,sources):
            tokens=count(src)
            for k,v in tokens.items():totals[lang][k]+=v
            results=[]
            for inputs,expected in CASES[case]:
                if lang.startswith("EVO"):
                    actual=json.loads(run(src+"\nprint json.stringify(solve("+",".join(literal(x) for x in inputs)+"))"))
                elif lang=="Python":
                    ns={};exec(src,ns);actual=ns["solve"](*inputs)
                elif node:
                    p=subprocess.run([node,"-e",src+";console.log(JSON.stringify(solve("+",".join(literal(x) for x in inputs)+")))"],check=True,capture_output=True,text=True,timeout=5)
                    actual=json.loads(p.stdout)
                else:continue
                assert type(actual)==type(expected) and actual==expected,(case,lang,inputs,actual)
                executed[lang]+=1;results.append({"inputs":inputs,"expected":expected,"actual":actual})
            rows.append(dict(case=case,language=lang,source=src,tokens=tokens,tests=results))
    streams=[]
    for name,(chunks,expected,final) in STREAMS.items():
        stream=Stream(data=True);events=[]
        for chunk in chunks:events.extend(stream.feed(chunk))
        result=stream.finish()
        assert [x["status"] for x in events]==expected and result["status"]==final,(name,events,result)
        streams.append(dict(case=name,events=events,final=result))
    repairs=[]
    for name,src,limit,expected in REPAIRS:
        result=plan(src,data=True,max_edits=limit)
        assert bool(result["accepted"])==(expected is not None),(name,result)
        if expected is not None:assert run(result["source"])==expected
        else:assert result["source"]==src
        repairs.append(dict(case=name,source=src,result=result))
    summary=dict(tokens=totals,executed=executed,streams=len(streams),repairs_accepted=sum(bool(x["result"]["accepted"]) for x in repairs),repairs_refused=sum(not x["result"]["accepted"] for x in repairs))
    args.out.write_text(json.dumps(dict(summary=summary,functions=rows,streams=streams,repairs=repairs,caveat="Shared JSON-domain function snippets; no harness or model usage. EVO 0.16 style executed on current compatible runtime. Stream recompiles at line commits, not a whole-grammar mask."),ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
