"""Regression corpus for safe repair candidates and feedback token cost."""
import argparse
import contextlib
import io
import json
import tempfile
from pathlib import Path
import evo
import evo_repair

ENCODINGS=("o200k_base","cl100k_base")
LIB='fn int total(int x)=>x*2\nfn int teat(int x)=>x\nfn int tent(int x)=>x\nfn int sum(int x)=>x'
CASES=[
    ("transpose",'print p.ttoal(3)','print p.total(3)','6\n'),
    ("missing",'print p.totl(4)','print p.total(4)','8\n'),
    ("extra",'print p.totall(5)','print p.total(5)','10\n'),
    ("substitute",'print p.totxl(6)','print p.total(6)','12\n'),
    ("comments",'print p.ttoal(7) # p.ttoal\nprint "p.ttoal"','print p.total(7) # p.ttoal\nprint "p.ttoal"','14\np.ttoal\n'),
    ("multiple",'print p.totl(1)\nprint p.totla(2)','print p.total(1)\nprint p.total(2)','2\n4\n'),
    ("reveals_type_error",'print p.ttoal("bad")',None,None),
    ("ambiguous",'print p.text(2)',None,None),
    ("repeated_same_line",'print p.ttoal(2),p.ttoal(3)',None,None),
    ("bracket",'print p["ttoal"](2)',None,None),
    ("special_member",'print p.sums(2)',None,None),
]
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("evo_repairs_results.json"))
    args=parser.parse_args()
    import tiktoken
    enc={n:tiktoken.get_encoding(n) for n in ENCODINGS}
    def count(s):return {n:len(e.encode(s)) for n,e in enc.items()}
    rows=[]
    for name,body,fixed,expected in CASES:
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);main=root/"main.evo"
            (root/"lib.evo").write_text(LIB)
            src="import lib as p\n"+body+"\n"
            main.write_text(src)
            result=evo_repair.plan(src,main)
            assert main.read_text()==src
            if fixed is not None:
                assert result["source"]=="import lib as p\n"+fixed+"\n" and not result["remaining"]
                with contextlib.redirect_stdout(io.StringIO()) as out:evo.run(result["source"],str(main))
                assert out.getvalue()==expected,(name,out.getvalue())
            else:
                assert result["source"]==src and result["remaining"] and not result["accepted"]
            # Stable relative labels so feedback counts do not depend on temporary paths.
            issue=result["initial"][0].copy();issue["file"]="main.evo"
            plain=f"{issue['file']}:{issue['line']} {issue['code']}: {issue['message']}"
            hint=plain+" | "+issue["hint"]
            compact=json.dumps(issue,separators=(",",":"))
            rows.append(dict(case=name,source=src,expected_repair=fixed is not None,
                edits=len(result["accepted"]),correct=True,output=expected,
                plain_tokens=count(plain),hint_tokens=count(hint),json_tokens=count(compact)))
    report=dict(cases=rows,accepted_cases=sum(r["edits"]>0 for r in rows),
                refused_cases=sum(r["edits"]==0 for r in rows),
                caveat="Hand-authored faults and exact runtime checks after accepted repairs. Feedback token counts are not model repair usage.")
    args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(f"{report['accepted_cases']} repaired and runtime-verified; {report['refused_cases']} intentionally refused.")
    for n in ENCODINGS:
        print(n,{k:sum(r[k][n] for r in rows) for k in ("plain_tokens","hint_tokens","json_tokens")})
if __name__=="__main__":main()
