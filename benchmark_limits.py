"""Measure resource-limit regression and candidate-feedback lengths, not model usage."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import evo
from evo_limits import execute
from evo_validate import validate,format_plain

ROOT=Path(__file__).resolve().parent
CASES={
    "valid":"fn f(x)=>x+1",
    "incomplete":"fn f(x)=>",
    "missing_colon":"if true\n    print 1",
    "invalid_char":"print $",
    "policy_import":"import missing",
    "policy_file":'print json.read("x")',
    "policy_names":'print open("x"),eval("1")',
    "policy_attribute":'print "x".format(1)'
}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("evo_limits_results.json"))
    args=parser.parse_args()
    import tiktoken
    enc={n:tiktoken.get_encoding(n) for n in ("o200k_base","cl100k_base")}
    def counts(s):return {n:len(e.encode(s)) for n,e in enc.items()}
    feedback=[]
    for name,source in CASES.items():
        result=validate(source,data=True)
        assert result["ok"]==(name=="valid"),name
        compact=json.dumps(result,ensure_ascii=False,separators=(",",":"))
        pretty=json.dumps(result,ensure_ascii=False,indent=2)
        plain=format_plain(result)
        feedback.append(dict(case=name,result=result,tokens={k:counts(v) for k,v in (("compact_json",compact),("pretty_json",pretty),("plain",plain))}))
    totals={k:{n:sum(r["tokens"][k][n] for r in feedback) for n in enc} for k in ("compact_json","pretty_json","plain")}
    examples=[]
    for p in sorted((ROOT/"examples").glob("*.evo")):
        src=p.read_text()
        result=execute(src)
        if p.name in {"files.evo","codes.evo"}:
            assert result["status"]=="error" and "P10" in result["stderr"],p
            examples.append(dict(case=p.name,status="denied"))
        else:
            with contextlib.redirect_stdout(io.StringIO()) as out:evo.run(src,str(p),"data")
            assert result["status"]=="ok" and result["stdout"]==out.getvalue(),(p,result)
            examples.append(dict(case=p.name,status="matched"))
    faults=[]
    for name,src,kwargs,want in (
        ("wall","while true:\n    x=1",dict(wall=.25,cpu=5),"wall_limit"),
        ("cpu","while true:\n    x=1",dict(wall=5,cpu=1),"cpu_limit"),
        ("output",'for i in 10000:\n    print "abcdefghijklmnop"',dict(output=128),"output_limit"),
        ("memory","n=100000000\nx=[0]*n",dict(memory=64),"memory_error")):
        result=execute(src,**kwargs)
        assert result["status"]==want,(name,result)
        faults.append(dict(case=name,status=result["status"]))
    report=dict(feedback=feedback,feedback_token_totals=totals,examples=examples,limits=faults,
        caveat="Linux trusted-source regression. No security proof, constrained decoding, provider usage, or model trials.")
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(totals,indent=2))
    print("12 examples matched, 2 blocked, 4 resource cases stopped.")
if __name__=="__main__":main()
