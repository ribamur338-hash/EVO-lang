"""Reproducible local numeric benchmark against frozen EVO 0.32 paths."""
import argparse
import json
import platform
import random
from fractions import Fraction
from pathlib import Path
import math
import evo_runtime as rt
from benchmark_compiler_031 import paired

def old_stats(values):
    count=0;total=0;shift=0;low=high=None;has_float=False
    for value in values:
        kind=type(value)
        if kind not in (int,float) or (kind is float and not math.isfinite(value)):
            raise rt.EvoError("stats requires finite numbers, not booleans or other values")
        if kind is float:
            has_float=True
            n,k=rt._evo_dyadic(value)
            if k>shift:total<<=k-shift;shift=k
            total+=n<<(shift-k)
        else:total+=value<<shift if shift else value
        if count==0:low=high=value
        else:
            if value<low:low=value
            if value>high:high=value
        count+=1
    exact=Fraction(total,1<<shift) if has_float else total
    return dict(count=count,sum=float(exact) if has_float else total,min=low,max=high,mean=float(exact/count) if count else None)

def old_prod(values):
    total=1
    for v in values:
        kind=rt._evo_number(v)
        total*=v if kind is int else Fraction(v)
    return rt._evo_round_number(total)

def old_base(value,radix):
    rt._evo_int_args("base",value,radix)
    if not 2<=radix<=36:raise rt.EvoError("base radix must be in [2,36]")
    if value==0:return "0"
    digits="0123456789abcdefghijklmnopqrstuvwxyz";negative=value<0;n=abs(value);out=[]
    while n:
        n,r=divmod(n,radix);out.append(digits[r])
    return ("-" if negative else "")+"".join(reversed(out))

def measure():
    rng=random.Random(33)
    ints=[rng.randrange(-1000,1000) for _ in range(30000)]
    floats=[rng.uniform(-1,1) for _ in ints]
    factors=[rng.randrange(2,10000) for _ in range(20000)]
    fractions=[rng.uniform(.99,1.01) for _ in range(3000)]
    mixed=[2,.5]*1500
    n=rng.getrandbits(30000)
    cases={
        "stats_int_30k":(lambda:old_stats(ints),lambda:rt._evo_stats(ints)),
        "stats_float_30k":(lambda:old_stats(floats),lambda:rt._evo_stats(floats)),
        "prod_int_20k":(lambda:old_prod(factors),lambda:rt.prod(factors)),
        "prod_float_3k":(lambda:old_prod(fractions),lambda:rt.prod(fractions)),
        "prod_mixed_3k":(lambda:old_prod(mixed),lambda:rt.prod(mixed)),
        "prod_small_int":(lambda:old_prod([2,3,4]),lambda:rt.prod([2,3,4])),
        "base2_30k_bits":(lambda:old_base(n,2),lambda:rt.base(n,2)),
        "base16_30k_bits":(lambda:old_base(n,16),lambda:rt.base(n,16)),
    }
    out={"kind":"local_numeric_microbenchmark_not_model_usage","baseline":"0.32","python":platform.python_version(),"machine":platform.machine(),"repeats":7,"cases":{}}
    for name,(old,new) in cases.items():
        expected,actual=old(),new()
        assert actual==expected and type(actual) is type(expected),name
        if isinstance(actual,dict):assert all(type(actual[k]) is type(expected[k]) for k in actual)
        out["cases"][name]={"equal":True,**paired(old,new,repeats=7)}
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path);a=p.parse_args()
    result=measure()
    if a.out:a.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
