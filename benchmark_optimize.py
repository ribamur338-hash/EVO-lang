"""Measure AST-identical optimization on canonical and verbose trusted code."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import evo
from evo_optimize import optimize,token_counter,ENCODINGS,fingerprint

ROOT=Path(__file__).resolve().parent
VERBOSE={
    "spacing":"xs = [ 1, 2, 3 ]\nprint sum ( xs ), len ( xs )\n",
    "negation":"x = 0\nprint not ( x == 1 )\n",
    "increment":"x = 1\nx += 1\nx -= 1\nprint x\n",
    "range":"for i in range(0, 3):\n    print ( i )\n",
    "typed":"fn int add ( int a, int b = 2 ) => ( a + b )\nprint add ( 4 )\n",
    "precedence":"print ( 1 + 2 ) * 3, ( 2 ** 3 ) ** 2\n",
    "strings":'print ( "hello # world" ), ( "not" ) # keep this\n',
    "assertion":"assert ( 1 + 2 ) == 3\nprint ( 4 )\n",
}
def run(src,filename):
    with contextlib.redirect_stdout(io.StringIO()) as out:evo.run(src,filename)
    return out.getvalue()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("evo_optimize_results.json"))
    args=parser.parse_args()
    target=args.out.resolve()
    os.chdir(ROOT)
    count=token_counter()
    rows=[]
    for group,sources in (("canonical",{p.name:p.read_text() for p in sorted((ROOT/"examples").glob("*.evo"))}),("verbose",VERBOSE)):
        for name,src in sources.items():
            result=optimize(src,counter=count)
            updated=result["source"]
            assert fingerprint(src)==fingerprint(updated)
            assert all(result["after"][k]<=result["before"][k] for k in ENCODINGS)
            assert run(src,name)==run(updated,name),name
            rows.append(dict(group=group,case=name,original_source=src,**result))
    totals={}
    for group in ("canonical","verbose"):
        subset=[r for r in rows if r["group"]==group]
        totals[group]=dict(cases=len(subset),improved=sum(r["source"]!=r["original_source"] for r in subset),
            tokens={k:{field:sum(r[field][k] for r in subset) for field in ("before","after")} for k in ENCODINGS})
    target.write_text(json.dumps(dict(totals=totals,examples=rows,
        caveat="Hand-selected corpus, exact generated AST and source maps, output regression on trusted source. No global optimum or provider token savings claim."),indent=2)+"\n")
    print(json.dumps(totals,indent=2))
if __name__=="__main__":main()
