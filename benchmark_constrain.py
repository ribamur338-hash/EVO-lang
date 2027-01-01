"""Finite-menu token mask and one-colon repair regression; no model calls."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import evo
from evo_constrain import build,mask
from evo_syntaxfix import plan
from evo_optimize import ENCODINGS

MENUS=[
    ("arithmetic",{"prefix":"print ","suffixes":["1+2","3","1+","open(\"x\")","(3)"]},{0:"3\n",1:"3\n",4:"3\n"},""),
    ("reference",{"prefix":"solve(xs)=","suffixes":["xs.sum","sum(xs)","xs.len","xs.sum("],"reference":"solve(xs)=xs.sum"},{0:"6\n",1:"6\n"},"\nprint solve([1,2,3])"),
    ("unicode",{"prefix":"print ","suffixes":['"café"','"💡"','"bad','json.read("x")']},{0:"café\n",1:"💡\n"},""),
    ("block",{"prefix":"if true","suffixes":[":\n    print 1","\n    print 1",":",":\n    print eval(\"1\")"]},{0:"1\n"},""),
    ("empty",{"prefix":"print 1","suffixes":["","\nprint 2","\nimport missing"]},{0:"1\n",1:"1\n2\n"},""),
    ("no_valid",{"prefix":"print ","suffixes":["1+","open(\"x\")","("]},{},""),
]
REPAIRS=[
    ("if","if true\n    print 1","1\n"),
    ("function","fn f(x) # keep\n    return x+1\nprint f(2)","3\n"),
    ("for","for x in [1,2]\n    print x","1\n2\n"),
    ("else","if false:\n    print 1\nelse\n    print 2","2\n"),
    ("catch","try:\n    raise \"x\"\ncatch e\n    print e","x\n"),
    ("finally","try:\n    print 1\nfinally\n    print 2","1\n2\n"),
    ("no_body","if true",None),
    ("bad_expr","print (1+2",None),
    ("two_missing","if true\n    print 1\nelse\n    print 2",None),
    ("policy","if true\n    print open(\"x\")",None),
    ("already_valid","if true:\n    print 1",None),
    ("unknown","fn f(x)=>",None),
]
def run(src):
    with contextlib.redirect_stdout(io.StringIO()) as out:evo.run(src,profile="data")
    return out.getvalue()

def endpoints(report):
    """Enumerate all finite terminal paths, not just paths expected to pass."""
    stack=[([],0)];found={}
    while stack:
        path,index=stack.pop()
        current=mask(report,path)
        assert current["valid_prefix"]
        if current["terminal"] is not None:found[current["terminal"]]=path
        for token in current["allowed"]:
            stack.append((path+[token],report["nodes"][index][1][token]))
    return found

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("evo_constrain_results.json"))
    args=parser.parse_args()
    import tiktoken
    menus=[];repairs=[]
    for enc in ENCODINGS:
        tokenizer=tiktoken.get_encoding(enc)
        for name,request,expected,tail in MENUS:
            r=build(request,encoding=enc,data=True)
            actual=endpoints(r)
            assert set(actual)==set(expected),(name,actual)
            assert not mask(r,[-1])["valid_prefix"]
            for row in r["accepted"]:
                i=row["index"]
                assert actual[i]==row["tokens"]
                assert tokenizer.decode(actual[i])==request["suffixes"][i]
                assert run(request["prefix"]+row["suffix"]+tail)==expected[i]
            menus.append(dict(case=name,encoding=enc,submitted=len(request["suffixes"]),
                accepted=len(actual),rejected=len(r["rejected"]),nodes=len(r["nodes"]),
                accepted_rows=r["accepted"],rejected_rows=r["rejected"]))
    for name,src,expected in REPAIRS:
        result=plan(src,data=True)
        assert bool(result["accepted"])==(expected is not None),(name,result)
        if expected is not None:assert run(result["source"])==expected
        else:assert result["source"]==src
        repairs.append(dict(case=name,accepted=bool(result["accepted"]),source=src,proposal=result["source"],expected=expected))
    totals={enc:{k:sum(r[k] for r in menus if r["encoding"]==enc) for k in ("submitted","accepted","rejected","nodes")} for enc in ENCODINGS}
    summary=dict(menus=totals,repairs_accepted=sum(r["accepted"] for r in repairs),repairs_refused=sum(not r["accepted"] for r in repairs))
    args.out.write_text(json.dumps(dict(summary=summary,menus=menus,repairs=repairs,caveat="Finite provided suffixes, not a general grammar mask or actual model trial. Accepted paths execute only hand-authored trusted fixtures; no security certification."),ensure_ascii=False,indent=2)+"\n")
    print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
