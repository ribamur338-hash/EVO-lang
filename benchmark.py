"""Measure full-program size, output equivalence and local execution time."""
import argparse
import contextlib
import io
import json
import statistics
import time
from pathlib import Path
import evo

ROOT=Path(__file__).resolve().parent

def execute(code):
    with contextlib.redirect_stdout(io.StringIO()) as out:
        exec(code,{"__name__":"__main__"})
    return out.getvalue()

def median_ms(code,repeats):
    times=[]
    for _ in range(repeats):
        start=time.perf_counter_ns()
        execute(code)
        times.append((time.perf_counter_ns()-start)/1e6)
    return statistics.median(times)

def main():
    import os
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tokens",action="store_true",help="Measure o200k_base and cl100k_base using tiktoken.")
    p.add_argument("--repeats",type=int,default=30)
    p.add_argument("--out",type=Path,default=Path("evo_full_program_results.json"))
    args=p.parse_args()
    if args.repeats<1:p.error("repeats must be positive")
    outpath=args.out.resolve()
    os.chdir(ROOT)
    encs={}
    if args.tokens:
        try:import tiktoken
        except ImportError:p.error("Install tiktoken with python -m pip install tiktoken")
        encs={n:tiktoken.get_encoding(n) for n in ("o200k_base","cl100k_base")}
    results=[]
    for path in sorted((ROOT/"examples").glob("*.evo")):
        src=path.read_text(encoding="utf-8");ref=path.with_suffix(".py").read_text(encoding="utf-8")
        start=time.perf_counter_ns();generated=evo.transpile(src);transpile_ms=(time.perf_counter_ns()-start)/1e6
        ec=compile(generated,str(path),"exec");pc=compile(ref,str(path.with_suffix(".py")),"exec")
        a=execute(ec);b=execute(pc)
        if a!=b:raise AssertionError(f"Different output: {path.name}: {a!r} != {b!r}")
        row={"program":path.stem,"same_output":True,"evo_chars":len(src),"python_chars":len(ref),"transpile_ms_once":transpile_ms,"evo_generated_exec_median_ms":median_ms(ec,args.repeats),"python_exec_median_ms":median_ms(pc,args.repeats),"tokens":{n:{"evo":len(e.encode_ordinary(src)),"python":len(e.encode_ordinary(ref))} for n,e in encs.items()}}
        results.append(row)
        print(f"{path.stem:12} PASS  chars EVO/Python {len(src)}/{len(ref)}",row["tokens"])
    totals={n:{k:sum(r["tokens"][n][k] for r in results) for k in ("evo","python")} for n in encs}
    report={"description":"Selected paired examples, no model generation or reliability benchmark. Timings are local microbenchmarks of already compiled Python, excluding transpilation unless noted; not native code performance.","repeats":args.repeats,"results":results,"token_totals":totals}
    outpath.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(f"{len(results)} programs matched Python output. Results: {outpath}")
    if not encs:print("Token counts omitted; run with --tokens to measure them.")
if __name__=="__main__":main()
