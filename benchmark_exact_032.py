"""Local streaming exact arithmetic benchmark, not model usage."""
import argparse
import json
import math
import platform
import random
from fractions import Fraction
from pathlib import Path
import evo_runtime as rt
from benchmark_compiler_031 import paired

def old_stats(values):
    count=0;total=0;low=high=None;has_float=False
    for value in values:
        kind=type(value)
        if kind not in (int,float) or (kind is float and not math.isfinite(value)):
            raise rt.EvoError("stats requires finite numbers, not booleans or other values")
        if kind is float:has_float=True;total+=Fraction(value)
        else:total+=value
        if not count:low=high=value
        else:
            if value<low:low=value
            if value>high:high=value
        count+=1
    mean=float(total/count) if count else None
    return dict(count=count,sum=float(total) if has_float else total,min=low,max=high,mean=mean)

def old_dist2(a,b):
    if type(a) is not list or type(b) is not list or len(a)!=len(b):raise ValueError("invalid shape")
    total=0
    for x,y in zip(a,b):
        tx,ty=rt._evo_number(x),rt._evo_number(y)
        delta=x-y if tx is ty is int else Fraction(x)-Fraction(y)
        total+=delta*delta
    return float(total) if isinstance(total,Fraction) else total

def measure():
    rng=random.Random(32)
    a=[rng.uniform(-1,1) for _ in range(30000)]
    b=[rng.uniform(-1,1) for _ in range(30000)]
    ints=[rng.randrange(-1000,1000) for _ in range(30000)]
    wide=([1e100,2**-1074,-1e100,2**100,-2**100,0.1]*5000)
    cases={
        "stats_float_30k":(lambda:old_stats(a),lambda:rt._evo_stats(a)),
        "stats_integer_30k":(lambda:old_stats(ints),lambda:rt._evo_stats(ints)),
        "stats_wide_30k":(lambda:old_stats(wide),lambda:rt._evo_stats(wide)),
        "dist2_float_30k":(lambda:old_dist2(a,b),lambda:rt.dist2(a,b)),
    }
    out={"kind":"local_exact_numeric_microbenchmark_not_model_usage","python":platform.python_version(),"machine":platform.machine(),
         "repeats":5,"cases":{}}
    for name,(old,new) in cases.items():
        expected,actual=old(),new()
        assert actual==expected and type(actual) is type(expected),name
        if isinstance(actual,dict):assert all(type(actual[k]) is type(expected[k]) for k in actual),name
        out["cases"][name]={"equal":True,**paired(old,new)}
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path);args=p.parse_args()
    result=measure()
    if args.out:args.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
