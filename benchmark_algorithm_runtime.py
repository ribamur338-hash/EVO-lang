"""Local 0.24/0.27 algorithm timing and peak traced allocations.
Only trusted fixed inputs; no model, no provider usage. Times are not portable.
"""
import argparse
import gc
import json
import math
import platform
import statistics
import time
import tracemalloc
from pathlib import Path
import evo_runtime as rt

def old_isprime(n):
    if n<2:return False
    if n%2==0:return n==2
    for divisor in range(3,math.isqrt(n)+1,2):
        if n%divisor==0:return False
    return True

def old_primes(n):
    if n<3:return []
    flags=bytearray(b"\x01")*n
    flags[:2]=b"\x00\x00"
    for p in range(2,math.isqrt(n-1)+1):
        if flags[p]:
            start=p*p
            flags[start:n:p]=b"\x00"*(((n-1-start)//p)+1)
    return [p for p in range(2,n) if flags[p]]

def old_balance(text):
    n=0
    for c in text:
        n+=1 if c=="(" else -1
        if n<0:return False
    return n==0

def sample(fn,repeats):
    elapsed=[]
    for _ in range(repeats):
        start=time.perf_counter_ns();result=fn()
        elapsed.append(time.perf_counter_ns()-start);del result
    gc.collect()
    tracemalloc.start()
    try:
        result=fn();_,peak=tracemalloc.get_traced_memory();del result
    finally:tracemalloc.stop()
    return {"median_ms":statistics.median(elapsed)/1e6,"peak_traced_bytes":peak}

def measure(repeats=5):
    xs=([3,-2,4,0,-8]*20000)
    runs=[i%50 for i in range(100000)]
    duplicates=[i//50 for i in range(100000)]
    balance="("*50000+")"*50000
    step=lambda a,v:max(v,a+v)
    increasing=lambda a,b:a<b
    same=lambda a,b:a==b
    cases={
        "prime_1e12":(lambda:old_isprime(1000000000039),lambda:rt.isprime(1000000000039)),
        "sieve_1m":(lambda:old_primes(1000000),lambda:rt.primes(1000000)),
        "fib_5000":(lambda:rt.fold(range(5000),[0,1],lambda a,i:[a[1],sum(a)])[0],lambda:rt.fib(5000)),
        "max_subarray_100k":(lambda:max(rt.scan(xs,0,step)),lambda:rt.scanmax(xs,0,step)),
        "longest_run_100k":(lambda:max([0]+[len(g) for g in rt.runs(runs,increasing)]),lambda:rt.maxrun(runs,increasing)),
        "runheads_100k":(lambda:[g[0] for g in rt.runs(duplicates,same)],lambda:rt.runheads(duplicates,same)),
        "balanced_100k":(lambda:old_balance(balance),lambda:rt.guardfold(balance,0,lambda a,c:a+(1 if c=="(" else -1),lambda a:a>=0)==0),
    }
    out={"kind":"local_runtime_microbenchmark_not_model_usage","python":platform.python_version(),"machine":platform.machine(),
         "repeats":repeats,"cases":{}}
    for name,(old,new) in cases.items():
        if old()!=new():raise AssertionError(name)
        a,b=sample(old,repeats),sample(new,repeats)
        out["cases"][name]={"equal":True,"old":a,"new":b}
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path);args=p.parse_args()
    report=measure()
    if args.out:args.out.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))
