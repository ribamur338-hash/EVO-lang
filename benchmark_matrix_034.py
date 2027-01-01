"""Local 0.33 vs 0.34 matrix/collection runtime benchmark; no model usage."""
import argparse
import json
import platform
import random
from pathlib import Path
import evo_runtime as rt
from benchmark_compiler_031 import paired

def old_scaled(values):
    if not any(type(x) is float for x in values):return values,0,False
    pairs=[]
    for x in values:
        if type(x) is float:
            n,d=x.as_integer_ratio();pairs.append((n,d.bit_length()-1))
        else:pairs.append((x,0))
    shift=max(k for _,k in pairs)
    return [n<<(shift-k) for n,k in pairs],shift,True

def old_dot(a,b):
    av,ak,af=a;bv,bk,bf=b
    total=sum(map(rt._evo_operator_mul,av,bv))
    if af or bf:
        shift=ak+bk
        return float(rt._evo_fraction(total,1<<shift)) if shift else float(total)
    return total

def old_matmul(a,b):
    sa,sb=rt._evo_shape(a),rt._evo_shape(b)
    if not sa or not sb:raise rt.EvoError("@ requires a vector or matrix on both sides")
    if sa[-1]!=sb[0]:raise rt.EvoError("@ dimension mismatch")
    if len(sa)==1 and len(sb)==1:return old_dot(old_scaled(a),old_scaled(b))
    if len(sb)==1:
        right=old_scaled(b)
        return [old_dot(old_scaled(row),right) for row in a]
    cols=[old_scaled(col) for col in zip(*b)]
    if len(sa)==1:
        left=old_scaled(a)
        return [old_dot(left,col) for col in cols]
    return [[old_dot(left,col) for col in cols] for left in map(old_scaled,a)]

def old_mul(a,b):
    sa,sb=rt._evo_shape(a),rt._evo_shape(b)
    if sa and sb and sa!=sb:raise rt.EvoError(".* requires matching shapes or a scalar")
    def multiply(x,y):
        if isinstance(x,list):
            if isinstance(y,list):return [multiply(u,v) for u,v in zip(x,y)]
            return [multiply(u,y) for u in x]
        if isinstance(y,list):return [multiply(x,v) for v in y]
        return rt._evo_round_number(rt._evo_product(x,y))
    return multiply(a,b)

def old_union(left,right):
    a,b=dict.fromkeys(left),dict.fromkeys(right)
    return list(a)+[x for x in b if x not in a]

def old_chunks(values,size):
    if type(size) is not int or size<=0:raise rt.EvoError("chunks size must be a positive integer")
    result=[];batch=[]
    for value in values:
        batch.append(value)
        if len(batch)==size:
            result.append(batch);batch=[]
    if batch:result.append(batch)
    return result

def assert_exact(a,b):
    assert type(a) is type(b)
    if isinstance(a,list):
        assert len(a)==len(b)
        for u,v in zip(a,b):assert_exact(u,v)
    elif type(a) is float:assert a.hex()==b.hex()
    else:assert a==b

def measure():
    r=random.Random(34)
    dense=[[r.randrange(-10,11) for _ in range(72)] for _ in range(72)]
    floats=[[r.uniform(-1,1) for _ in range(48)] for _ in range(48)]
    sparse=[]
    for _ in range(96):
        row=[0]*256
        for i in r.sample(range(256),8):row[i]=r.randrange(1,10)
        sparse.append(row)
    right=[[r.randrange(-10,11) for _ in range(96)] for _ in range(256)]
    vector=[r.uniform(-1,1) for _ in range(30000)]
    mixed=[r.randrange(-2**70,2**70) if i%2 else r.uniform(-1,1) for i in range(30000)]
    xs=list(range(200000));ys=list(range(100000,300000))
    cases={
      "dense_int_72x72":(lambda:old_matmul(dense,dense),lambda:rt._evo_matmul(dense,dense)),
      "dense_float_48x48":(lambda:old_matmul(floats,floats),lambda:rt._evo_matmul(floats,floats)),
      "sparse_int_96x256x96":(lambda:old_matmul(sparse,right),lambda:rt._evo_matmul(sparse,right)),
      "float_dot_30k":(lambda:old_matmul(vector,vector),lambda:rt._evo_matmul(vector,vector)),
      "float_elementwise_30k":(lambda:old_mul(vector,vector),lambda:rt._evo_mul(vector,vector)),
      "mixed_elementwise_30k":(lambda:old_mul(vector,mixed),lambda:rt._evo_mul(vector,mixed)),
      "union_200k_each":(lambda:old_union(xs,ys),lambda:rt._evo_setop(xs,ys,"union")),
      "chunks_200k_size32":(lambda:old_chunks(xs,32),lambda:rt.chunks(xs,32)),
    }
    out={"kind":"local_runtime_microbenchmark_not_model_usage","baseline":"0.33","python":platform.python_version(),"machine":platform.machine(),"repeats":7,"cases":{}}
    for name,(old,new) in cases.items():
        assert_exact(old(),new())
        out["cases"][name]={"equal":True,**paired(old,new,repeats=7)}
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path);a=p.parse_args()
    result=measure()
    if a.out:a.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
