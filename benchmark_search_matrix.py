"""0.28 reproducible local benchmarks: old implementations vs new primitives."""
import argparse
import json
import platform
import random
from pathlib import Path
import evo_runtime as rt
from benchmark_algorithm_runtime import sample

def old_dot(a,b):
    total=0
    for x,y in zip(a,b):total+=rt._evo_product(x,y)
    return rt._evo_round_number(total)

def old_matmul(a,b):
    sa,sb=rt._evo_shape(a),rt._evo_shape(b)
    assert len(sa)==len(sb)==2 and sa[-1]==sb[0]
    cols=list(zip(*b))
    return [[old_dot(row,col) for col in cols] for row in a]

def old_unique(xs):
    seen=set();out=[]
    for x in xs:
        if x not in seen:seen.add(x);out.append(x)
    return out

def source_tokens():
    """Execute reference pairs before counting every source token, including imports."""
    import contextlib
    import io
    import evo
    import tiktoken
    pairs={
        "binary_search":("solve(x)=apply(bsearch,x)","from bisect import bisect_left\ndef solve(x):\n a,k=x\n i=bisect_left(a,k)\n return i if i<len(a) and a[i]==k else -1",[[[1,2,2,4],2],[[1,2],0],[[],7]]),
        "equal_range":("solve(x)=apply(bounds,x)","from bisect import bisect_left,bisect_right\ndef solve(x):return [bisect_left(*x),bisect_right(*x)]",[[[1,2,2,4],2],[[1,2],0],[[],7]]),
        "top_k":("solve(x)=apply(top,x)","from heapq import nlargest\ndef solve(x):return nlargest(x[1],x[0])",[[[1,2,2,4],2],[[1,2],0],[[],7]]),
    }
    out={}
    for name,(es,ps,inputs) in pairs.items():
        ns={};exec(ps,ns)
        for x in inputs:
            stream=io.StringIO()
            with contextlib.redirect_stdout(stream):
                evo.run(es+"\nprint json.stringify(solve(json.parse("+json.dumps(json.dumps(x))+")))",profile="data")
            assert json.loads(stream.getvalue())==ns["solve"](x),name
        counts={}
        for encoding in ("o200k_base","cl100k_base"):
            enc=tiktoken.get_encoding(encoding)
            counts[encoding]={"evo":len(enc.encode_ordinary(es)),"python":len(enc.encode_ordinary(ps))}
        out[name]={"cases":len(inputs),"tokens":counts}
    return out

def measure():
    rng=random.Random(28)
    xs=[rng.randrange(50000) for _ in range(100000)]
    ordered=sorted(xs);a=ordered[::2];b=ordered[1::2]
    ints=[[rng.randrange(-50,51) for _ in range(80)] for _ in range(80)]
    floats=[[rng.uniform(-1,1) for _ in range(32)] for _ in range(32)]
    cases={
        "search_100k":(lambda:rt.indexof(ordered,49999),lambda:rt.bsearch(ordered,49999)),
        "top10_100k":(lambda:sorted(xs,reverse=True)[:10],lambda:rt.top(xs,10)),
        "merge_100k":(lambda:sorted(a+b),lambda:rt.merge(a,b)),
        "unique_100k":(lambda:old_unique(xs),lambda:rt._evo_unique(xs)),
        "int_matrix_80":(lambda:old_matmul(ints,ints),lambda:rt._evo_matmul(ints,ints)),
        "float_matrix_32":(lambda:old_matmul(floats,floats),lambda:rt._evo_matmul(floats,floats)),
    }
    out={"kind":"local_runtime_microbenchmark_not_model_usage","python":platform.python_version(),"machine":platform.machine(),"repeats":5,"cases":{}}
    for name,(old,new) in cases.items():
        assert old()==new(),name
        out["cases"][name]={"equal":True,"old":sample(old,5),"new":sample(new,5)}
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path);p.add_argument("--tokens",action="store_true");args=p.parse_args()
    report=measure()
    if args.tokens:report["source_pairs"]=source_tokens()
    if args.out:args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
