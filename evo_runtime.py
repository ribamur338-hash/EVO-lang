"""EVO runtime (Python 3.10+). Local, trusted programs only."""
from pathlib import Path
import json as _json
import math
from fractions import Fraction as _evo_fraction
from math import isfinite as _evo_isfinite
import builtins as _evo_builtins

class EvoError(RuntimeError): pass

def _evo_iter(value):
    if isinstance(value, bool):
        raise EvoError("A boolean is not a range.")
    return range(value) if isinstance(value, int) else iter(value)

def _evo_group(pairs):
    groups={}
    for key,item in pairs:
        groups.setdefault(key,[]).append(item)
    return groups

def _evo_freq(values):
    counts={}
    for key in values:
        counts[key]=counts.get(key,0)+1
    return counts

def _evo_stats(values):
    # Integer-only sums stay exact; binary floats are accumulated exactly as
    # rational values, then rounded once on conversion back to a float.
    count=0
    total=0
    low=high=None
    has_float=False
    for value in values:
        kind=_evo_builtins.type(value)
        if kind not in (_evo_builtins.int,_evo_builtins.float) or (kind is _evo_builtins.float and not _evo_isfinite(value)):
            raise EvoError("stats requires finite numbers, not booleans or other values")
        if kind is _evo_builtins.float:
            has_float=True
            total+=_evo_fraction(value)
        else:
            total+=value
        if count==0:
            low=high=value
        else:
            if value<low:low=value
            if value>high:high=value
        count+=1
    # Python raises OverflowError if a requested float result is unrepresentable.
    mean=_evo_builtins.float(total/count) if count else None
    return {"count":count,"sum":_evo_builtins.float(total) if has_float else total,
            "min":low,"max":high,"mean":mean}

def _evo_order(values, descending=False, keyed=False):
    if not keyed:
        return _evo_builtins.sorted(values,reverse=descending)
    pairs=_evo_builtins.sorted(values,key=lambda pair:pair[0],reverse=descending)
    return [item for key,item in pairs]

def _evo_unique(values, keyed=False):
    seen=_evo_builtins.set()
    result=[]
    for value in values:
        key,item=value if keyed else (value,value)
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result

def _evo_find(values):
    return _evo_builtins.next(_evo_builtins.iter(values),None)

def _evo_setop(left,right,op):
    # Both inputs must contain hashable elements; validate each once.
    a,b=_evo_builtins.dict.fromkeys(left),_evo_builtins.dict.fromkeys(right)
    if op=="union":
        return _evo_builtins.list(a)+[x for x in b if x not in a]
    if op=="intersection":
        return [x for x in a if x in b]
    if op=="difference":
        return [x for x in a if x not in b]
    return [x for x in a if x not in b]+[x for x in b if x not in a]

def _evo_zip(left,right):
    return [[a,b] for a,b in _evo_builtins.zip(left,right)]

def _evo_flat(values):
    result=[]
    for value in values:
        if _evo_builtins.isinstance(value,_evo_builtins.list):
            result.extend(value)
        else:
            result.append(value)
    return result

def _evo_number(value):
    kind=_evo_builtins.type(value)
    if kind not in (_evo_builtins.int,_evo_builtins.float) or (kind is _evo_builtins.float and not _evo_isfinite(value)):
        raise EvoError("array operations require finite numeric scalars, not booleans")
    return kind

def _evo_shape(value):
    if not _evo_builtins.isinstance(value,_evo_builtins.list):
        _evo_number(value)
        return []
    size=_evo_builtins.len(value)
    if not size:
        return [0]
    if _evo_builtins.isinstance(value[0],_evo_builtins.list):
        cols=_evo_builtins.len(value[0])
        for row in value:
            if not _evo_builtins.isinstance(row,_evo_builtins.list) or _evo_builtins.len(row)!=cols:
                raise EvoError("matrix must be rectangular")
            for item in row:_evo_number(item)
        return [size,cols]
    for item in value:_evo_number(item)
    return [size]

def _evo_transpose(value):
    shape=_evo_shape(value)
    if not shape:return value
    if _evo_builtins.len(shape)==1:return value.copy()
    if shape[1]==0:
        raise EvoError("cannot represent a zero-row matrix with nonzero columns")
    return [_evo_builtins.list(col) for col in _evo_builtins.zip(*value)]

def _evo_product(a,b):
    if _evo_builtins.type(a) is _evo_builtins.float or _evo_builtins.type(b) is _evo_builtins.float:
        return _evo_fraction(a)*_evo_fraction(b)
    return a*b

def _evo_round_number(value):
    return _evo_builtins.float(value) if _evo_builtins.isinstance(value,_evo_fraction) else value

def _evo_dot(a,b):
    total=0
    for x,y in _evo_builtins.zip(a,b):
        total+=_evo_product(x,y)
    return _evo_round_number(total)

def _evo_matmul(a,b):
    sa,sb=_evo_shape(a),_evo_shape(b)
    if not sa or not sb:
        raise EvoError("@ requires a vector or matrix on both sides")
    if sa[-1]!=sb[0]:
        raise EvoError("@ dimension mismatch")
    if _evo_builtins.len(sa)==1 and _evo_builtins.len(sb)==1:
        return _evo_dot(a,b)
    if _evo_builtins.len(sb)==1:
        return [_evo_dot(row,b) for row in a]
    cols=_evo_builtins.list(_evo_builtins.zip(*b))
    if _evo_builtins.len(sa)==1:
        return [_evo_dot(a,col) for col in cols]
    return [[_evo_dot(row,col) for col in cols] for row in a]

def _evo_mul(a,b):
    sa,sb=_evo_shape(a),_evo_shape(b)
    if sa and sb and sa!=sb:
        raise EvoError(".* requires matching shapes or a scalar")
    def multiply(x,y):
        if _evo_builtins.isinstance(x,_evo_builtins.list):
            if _evo_builtins.isinstance(y,_evo_builtins.list):
                return [multiply(u,v) for u,v in _evo_builtins.zip(x,y)]
            return [multiply(u,y) for u in x]
        if _evo_builtins.isinstance(y,_evo_builtins.list):
            return [multiply(x,v) for v in y]
        return _evo_round_number(_evo_product(x,y))
    return multiply(a,b)

# Bind the builtins independently of user variables. Generators stay lazy.
_evo_any=any
_evo_all=all

def read_text(path): return Path(path).read_text(encoding="utf-8")
def write_text(path, text): Path(path).write_text(text, encoding="utf-8")
def read_json(path): return _json.loads(read_text(path))
def write_json(path, value): write_text(path, _json.dumps(value, ensure_ascii=False))
class _Json:
    read = staticmethod(read_json)
    write = staticmethod(write_json)
    parse = staticmethod(_json.loads)
    stringify = staticmethod(lambda x: _json.dumps(x, ensure_ascii=False))
json = _Json()
def _evo_raise(value): raise EvoError(str(value))
def _evo_text(value):
    if value is None: return "null"
    if value is True: return "true"
    if value is False: return "false"
    return str(value)
def _evo_print(*args): print(*(_evo_text(x) for x in args))
