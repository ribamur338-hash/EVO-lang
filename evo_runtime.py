"""EVO runtime (Python 3.10+). Local, trusted programs only."""
from pathlib import Path
from pathlib import Path as _evo_Path
import json as _json
import csv as _evo_csvlib
import io as _evo_io
import re as _evo_re
import math
from fractions import Fraction as _evo_fraction
from math import isfinite as _evo_isfinite, comb as _evo_comb, perm as _evo_perm, gcd as _evo_gcd
import builtins as _evo_builtins
import inspect as _evo_inspect
import functools as _evo_functools
import heapq as _evo_heapq
from collections import deque as _evo_deque
from itertools import count as _evo_counter
from bisect import bisect_left as _evo_bisect_left, bisect_right as _evo_bisect_right
from itertools import chain as _evo_chain
from operator import mul as _evo_operator_mul

class EvoError(RuntimeError): pass
class EvoAssertion(EvoError): pass
_evo_Exception=Exception

def _evo_type_name(value):
    kind=_evo_builtins.type(value)
    names={_evo_builtins.int:"int",_evo_builtins.float:"float",_evo_builtins.str:"str",
           _evo_builtins.bool:"bool",_evo_builtins.list:"list",_evo_builtins.dict:"map",
           _evo_builtins.type(None):"null"}
    return names.get(kind,"fn" if _evo_builtins.callable(value) else kind.__name__)

def _evo_type_check(value,expected,context):
    kind=_evo_builtins.type(value)
    exact={"int":_evo_builtins.int,"float":_evo_builtins.float,"str":_evo_builtins.str,
           "bool":_evo_builtins.bool,"list":_evo_builtins.list,"map":_evo_builtins.dict,
           "null":_evo_builtins.type(None)}
    if (expected=="any" or (expected in exact and kind is exact[expected])
        or (expected=="num" and kind in (_evo_builtins.int,_evo_builtins.float))
        or (expected=="fn" and _evo_builtins.callable(value))):
        return
    raise TypeError(f"{context}: expected {expected}, got {_evo_type_name(value)}")

def _evo_typed(fn):
    # Runtime checks cover direct, indirect, imported and standalone calls.
    signature=_evo_inspect.signature(fn)
    params=tuple(signature.parameters.values())
    positional=_evo_builtins.all(p.kind is _evo_inspect.Parameter.POSITIONAL_OR_KEYWORD for p in params)
    checks=tuple((i,p.name,p.annotation) for i,p in _evo_builtins.enumerate(params)
                 if p.annotation is not _evo_inspect.Parameter.empty)
    result_kind=signature.return_annotation
    @_evo_functools.wraps(fn)
    def checked(*args,**kwargs):
        if positional and not kwargs and len(args)==len(params):
            for i,name,kind in checks:
                _evo_type_check(args[i],kind,f"{fn.__name__} argument {name}")
        else:
            bound=signature.bind(*args,**kwargs)
            bound.apply_defaults()
            for name,value in bound.arguments.items():
                kind=signature.parameters[name].annotation
                if kind is not _evo_inspect.Parameter.empty:
                    _evo_type_check(value,kind,f"{fn.__name__} argument {name}")
        result=fn(*args,**kwargs)
        if result_kind is not _evo_inspect.Signature.empty:
            _evo_type_check(result,result_kind,f"{fn.__name__} return")
        return result
    return checked

def _evo_exception_text(exc):
    return _evo_builtins.str(exc)

def _evo_assert_fail(line,message):
    raise EvoAssertion(f"Line {line}: assertion failed: {message}")

def _evo_throws(action,line,description):
    try:
        action()
    except _evo_Exception:
        return
    raise EvoAssertion(f"Line {line}: expected an error: {description}")

def _evo_coalesce(value,fallback):
    return fallback() if value is None else value

def _evo_recover(action,fallback):
    try:return action()
    except _evo_Exception:return fallback()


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

def _evo_dyadic(value):
    """Finite scalar as exact integer numerator over 2**shift."""
    if _evo_builtins.type(value) is _evo_builtins.int:return value,0
    n,d=value.as_integer_ratio()
    return n,d.bit_length()-1

def _evo_stats(values):
    # Align exact binary denominators once as needed, instead of allocating
    # and normalizing a Fraction for every input. One streaming sum state.
    count=0;total=0;shift=0
    low=high=None
    has_float=False
    kind_of=_evo_builtins.type
    integer,real=_evo_builtins.int,_evo_builtins.float
    for value in values:
        kind=kind_of(value)
        if kind is integer:
            total+=value<<shift if shift else value
        elif kind is real and _evo_isfinite(value):
            has_float=True
            n,k=_evo_dyadic(value)
            if k>shift:total<<=k-shift;shift=k
            total+=n<<(shift-k)
        else:
            raise EvoError("stats requires finite numbers, not booleans or other values")
        if count==0:
            low=high=value
        else:
            if value<low:low=value
            if value>high:high=value
        count+=1
    exact=_evo_fraction(total,1<<shift) if has_float else total
    mean=_evo_builtins.float(exact/count) if count else None
    return {"count":count,"sum":_evo_builtins.float(exact) if has_float else total,
            "min":low,"max":high,"mean":mean}

def _evo_order(values, descending=False, keyed=False):
    if not keyed:
        return _evo_builtins.sorted(values,reverse=descending)
    pairs=_evo_builtins.sorted(values,key=lambda pair:pair[0],reverse=descending)
    return [item for key,item in pairs]

def _evo_unique(values, keyed=False):
    if not keyed:return _evo_builtins.list(_evo_builtins.dict.fromkeys(values))
    seen=_evo_builtins.set()
    result=[]
    for value in values:
        key,item=value if keyed else (value,value)
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result

def indexof(xs,target):
    """First matching index, or -1. Lists and strings only."""
    kind=_evo_builtins.type(xs)
    if kind is _evo_builtins.str:return xs.find(target)
    if kind is not _evo_builtins.list:raise EvoError("indexof requires a list or string")
    try:return xs.index(target)
    except ValueError:return -1

def bsearch(xs,target):
    """First matching index in an ascending list, or -1."""
    if _evo_builtins.type(xs) is not _evo_builtins.list:raise EvoError("bsearch requires a sorted list")
    i=_evo_bisect_left(xs,target)
    return i if i<_evo_builtins.len(xs) and xs[i]==target else -1

def bounds(xs,target):
    """Half-open equal range, or identical insertion indices."""
    if _evo_builtins.type(xs) is not _evo_builtins.list:raise EvoError("bounds requires a sorted list")
    return [_evo_bisect_left(xs,target),_evo_bisect_right(xs,target)]

def top(xs,k,key=None,largest=True):
    """Stable partial selection in descending (or ascending) order."""
    if _evo_builtins.type(k) is not _evo_builtins.int or k<0:raise EvoError("top requires a nonnegative integer k")
    if key is not None and not _evo_builtins.callable(key):raise EvoError("top key must be callable or null")
    if _evo_builtins.type(largest) is not _evo_builtins.bool:raise EvoError("top largest must be boolean")
    if not k:return []
    select=_evo_heapq.nlargest if largest else _evo_heapq.nsmallest
    return select(k,xs,key=key)

def merge(*sequences):
    """Stable merge of ascending iterables; sorted input is a precondition."""
    if _evo_builtins.len(sequences)==2:
        return _evo_builtins.sorted(_evo_chain.from_iterable(sequences))
    return _evo_builtins.list(_evo_heapq.merge(*sequences))

def _evo_node(node):
    if _evo_builtins.type(node) not in (_evo_builtins.int,_evo_builtins.str):
        raise EvoError("graph vertices must be integers or strings, not booleans")

def _evo_graph(g,weighted=False):
    # Validate even unreachable edges; cache exact types for the hot loop.
    kind=_evo_builtins.type
    node_types=(_evo_builtins.int,_evo_builtins.str)
    if kind(g) is not _evo_builtins.dict:
        raise EvoError("graph requires an adjacency map")
    for u,edges in g.items():
        _evo_node(u)
        if kind(edges) is not _evo_builtins.list:
            raise EvoError("graph adjacency must be a list")
        if weighted:
            for edge in edges:
                if kind(edge) is not _evo_builtins.list or _evo_builtins.len(edge)!=2:
                    raise EvoError("weighted edges must be [vertex,weight]")
                v,w=edge
                if kind(v) not in node_types:
                    raise EvoError("graph vertices must be integers or strings, not booleans")
                if kind(w) is not _evo_builtins.int or w<0:
                    raise EvoError("dijkstra requires nonnegative integer weights")
        else:
            for v in edges:
                if kind(v) not in node_types:
                    raise EvoError("graph vertices must be integers or strings, not booleans")

def _evo_hops(g,s):
    distance={s:0}
    queue=_evo_deque([s])
    while queue:
        u=queue.popleft()
        d=distance[u]+1
        for v in g.get(u,()):
            if v not in distance:
                distance[v]=d
                queue.append(v)
    return distance

def bfs(g,s):
    """Breadth-first visit order, following adjacency order."""
    _evo_graph(g);_evo_node(s)
    # The output list doubles as the FIFO; no distance map is needed.
    out=[s];seen={s}
    for u in out:
        for v in g.get(u,()):
            if v not in seen:
                seen.add(v);out.append(v)
    return out

def hops(g,s):
    """Minimum edge count to each reachable vertex."""
    _evo_graph(g);_evo_node(s)
    return _evo_hops(g,s)

def dfs(g,s):
    """Depth-first preorder; explicit iterator stack, no recursion limit."""
    _evo_graph(g);_evo_node(s)
    seen={s};out=[s]
    stack=[_evo_builtins.iter(g.get(s,()))]
    while stack:
        for v in stack[-1]:
            if v not in seen:
                seen.add(v);out.append(v)
                stack.append(_evo_builtins.iter(g.get(v,())))
                break
        else:stack.pop()
    return out

def shortpath(g,s,t):
    """One minimum-hop path, breaking ties by adjacency order; null if absent."""
    _evo_graph(g);_evo_node(s);_evo_node(t)
    parents={s:None}
    queue=_evo_deque([s])
    while queue and t not in parents:
        u=queue.popleft()
        for v in g.get(u,()):
            if v not in parents:
                parents[v]=u
                if v==t:break
                queue.append(v)
    if t not in parents:return None
    out=[t]
    while out[-1]!=s:out.append(parents[out[-1]])
    out.reverse()
    return out

def dijkstra(g,s):
    """Exact minimum nonnegative integer path costs to reachable vertices."""
    _evo_graph(g,True);_evo_node(s)
    dist={s:0}
    serial=_evo_counter()
    heap=[(0,_evo_builtins.next(serial),s)]
    while heap:
        cost,_,u=_evo_heapq.heappop(heap)
        if cost!=dist[u]:continue
        for v,w in g.get(u,()):
            candidate=cost+w
            if v not in dist or candidate<dist[v]:
                dist[v]=candidate
                _evo_heapq.heappush(heap,(candidate,_evo_builtins.next(serial),v))
    return dist

def toposort(g):
    """Stable Kahn topological order; reject directed cycles."""
    _evo_graph(g)
    indegree=_evo_builtins.dict.fromkeys(g,0)
    for edges in g.values():
        for v in edges:indegree[v]=indegree.get(v,0)+1
    queue=_evo_deque(v for v,d in indegree.items() if d==0)
    out=[]
    while queue:
        u=queue.popleft();out.append(u)
        for v in g.get(u,()):
            indegree[v]-=1
            if indegree[v]==0:queue.append(v)
    if _evo_builtins.len(out)!=_evo_builtins.len(indegree):
        raise EvoError("toposort requires an acyclic directed graph")
    return out

def _evo_find(values):
    return _evo_builtins.next(_evo_builtins.iter(values),None)

def _evo_setop(left,right,op):
    # Both inputs must contain hashable elements; validate each once.
    if op=="union":
        # One ordered hash table, preserving the first representative.
        return _evo_builtins.list(_evo_builtins.dict.fromkeys(_evo_chain.from_iterable((left,right))))
    a,b=_evo_builtins.dict.fromkeys(left),_evo_builtins.dict.fromkeys(right)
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

# Standard collection utilities: eager, ordered results and explicit callbacks.
def fold(values,initial,fn):
    if not _evo_builtins.callable(fn):raise EvoError("fold requires a callable")
    acc=initial
    for value in values:acc=fn(acc,value)
    return acc

def chunks(values,size):
    if _evo_builtins.type(size) is not _evo_builtins.int or size<=0:
        raise EvoError("chunks size must be a positive integer")
    if _evo_builtins.type(values) is _evo_builtins.list:
        return [values[i:i+size] for i in _evo_builtins.range(0,_evo_builtins.len(values),size)]
    result=[];batch=[]
    for value in values:
        batch.append(value)
        if _evo_builtins.len(batch)==size:
            result.append(batch);batch=[]
    if batch:result.append(batch)
    return result

def spans(values,predicate=_evo_builtins.bool):
    """Maximal half-open runs of matching items; consume the input once."""
    if not _evo_builtins.callable(predicate):
        raise EvoError("spans requires a callable predicate")
    result=[]
    start=None
    end=0
    for value in values:
        if predicate(value):
            if start is None:start=end
        elif start is not None:
            result.append([start,end])
            start=None
        end+=1
    if start is not None:result.append([start,end])
    return result

def partition(values,fn):
    if not _evo_builtins.callable(fn):raise EvoError("partition requires a callable")
    yes=[];no=[]
    for value in values:(yes if fn(value) else no).append(value)
    return [yes,no]

def clamp(value,low,high):
    for x in (value,low,high):
        kind=_evo_builtins.type(x)
        if kind not in (_evo_builtins.int,_evo_builtins.float) or not (kind is _evo_builtins.int or _evo_isfinite(x)):
            raise EvoError("clamp requires finite numbers, not booleans")
    if low>high:raise EvoError("clamp lower bound exceeds upper bound")
    return low if value<low else high if value>high else value

# General-purpose arithmetic and sequence utilities.
def _evo_int_args(name,*values):
    if _evo_builtins.any(_evo_builtins.type(x) is not _evo_builtins.int for x in values):
        raise EvoError(f"{name} requires integers, not booleans")

def gcd(a,b):
    _evo_int_args("gcd",a,b)
    return math.gcd(a,b)

def lcm(a,b):
    _evo_int_args("lcm",a,b)
    return math.lcm(a,b)

def factorial(n):
    _evo_int_args("factorial",n)
    if n<0:raise EvoError("factorial requires a nonnegative integer")
    return math.factorial(n)

def comb(n,k):
    """Exact number of k-element combinations of n."""
    _evo_int_args("comb",n,k)
    if n<0 or k<0:raise EvoError("comb requires nonnegative integers")
    return _evo_comb(n,k)

def perm(n,k):
    """Exact number of ordered selections without replacement."""
    _evo_int_args("perm",n,k)
    if n<0 or k<0:raise EvoError("perm requires nonnegative integers")
    return _evo_perm(n,k)

def memo(fn,limit=128):
    """Cache successful calls to a pure function; arguments must be hashable."""
    if not _evo_builtins.callable(fn):raise EvoError("memo requires a callable")
    if limit is not None and (_evo_builtins.type(limit) is not _evo_builtins.int or limit<0):
        raise EvoError("memo limit must be a nonnegative integer or null")
    return _evo_functools.lru_cache(maxsize=limit,typed=True)(fn)

def lis(xs):
    """Length of a strictly increasing (not necessarily contiguous) subsequence."""
    if _evo_builtins.type(xs) is not _evo_builtins.list:raise EvoError("lis requires a list")
    tails=[]
    for v in xs:
        _evo_number(v)
        i=_evo_bisect_left(tails,v)
        if i==_evo_builtins.len(tails):tails.append(v)
        else:tails[i]=v
    return _evo_builtins.len(tails)

def _evo_sequences(a,b):
    if _evo_builtins.type(a) not in (_evo_builtins.str,_evo_builtins.list) or _evo_builtins.type(a) is not _evo_builtins.type(b):
        raise EvoError("sequence operations require two lists or two strings")
    return (a,b) if _evo_builtins.len(a)>=_evo_builtins.len(b) else (b,a)

def _evo_masks(b):
    # Bound alphabet storage; use scalar DP for high-cardinality strings.
    if _evo_builtins.type(b) is not _evo_builtins.str:return None
    masks={}
    for i,c in _evo_builtins.enumerate(b):
        if c not in masks and _evo_builtins.len(masks)>=256:return None
        masks[c]=masks.get(c,0)|(1<<i)
    return masks

def lcs(a,b):
    """Length of a longest common subsequence."""
    a,b=_evo_sequences(a,b)
    if not b:return 0
    masks=_evo_masks(b)
    if masks is not None:
        row=0
        for c in a:
            x=masks.get(c,0)|row
            row=x&~(x-((row<<1)|1))
        return row.bit_count()
    row=[0]*(_evo_builtins.len(b)+1)
    for u in a:
        diag=0
        for j,v in _evo_builtins.enumerate(b,1):
            old=row[j]
            row[j]=diag+1 if u==v else _evo_builtins.max(row[j-1],old)
            diag=old
    return row[-1]

def editdist(a,b):
    """Unit-cost Levenshtein distance (insert, delete, substitute)."""
    a,b=_evo_sequences(a,b)
    n=_evo_builtins.len(b)
    if not n:return _evo_builtins.len(a)
    masks=_evo_masks(b)
    if masks is not None:
        # Bit-parallel Levenshtein, bounded to n bits.
        full=(1<<n)-1;high=1<<(n-1)
        pv=full;mv=0;score=n
        for c in a:
            eq=masks.get(c,0);xv=eq|mv
            xh=(((eq&pv)+pv)^pv)|eq
            ph=mv|~(xh|pv);mh=pv&xh
            score+=(1 if ph&high else 0)-(1 if mh&high else 0)
            ph=(ph<<1)|1;mh<<=1
            pv=(mh|~(xv|ph))&full
            mv=ph&xv&full
        return score
    row=_evo_builtins.list(_evo_builtins.range(n+1))
    for i,u in _evo_builtins.enumerate(a,1):
        diag=row[0];row[0]=i
        for j,v in _evo_builtins.enumerate(b,1):
            old=row[j]
            row[j]=_evo_builtins.min(diag+(u!=v),old+1,row[j-1]+1)
            diag=old
    return row[-1]

def subsetsum(xs,target):
    """Whether a subset of nonnegative integers sums exactly to target."""
    _evo_int_args("subsetsum",target)
    if target<0 or _evo_builtins.type(xs) is not _evo_builtins.list:
        raise EvoError("subsetsum requires a list and nonnegative target")
    total=0;scale=0
    for v in xs:
        _evo_int_args("subsetsum",v)
        if v<0:raise EvoError("subsetsum requires nonnegative values")
        total+=v;scale=_evo_gcd(scale,v)
    if target>total:return False
    target=_evo_builtins.min(target,total-target)
    if not target:return True
    if target%scale:return False
    target//=scale
    # For vast target ranges avoid preallocating huge bitsets. Sparse
    # state growth can still be exponential; no resource-limit guarantee.
    if target>8_000_000:
        reachable={0}
        for v in xs:
            v//=scale
            if 0<v<=target:
                reachable.update(a+v for a in _evo_builtins.list(reachable) if a+v<=target)
                if target in reachable:return True
        return False
    # Only retain reachable sums up to the target, and avoid enormous shifts
    # for items larger than the target. Each shift consumes an item once.
    bits=1;mask=(1<<(target+1))-1
    for v in xs:
        v//=scale
        if 0<v<=target:
            bits=(bits|(bits<<v))&mask
            if (bits>>target)&1:return True
    return False

def knapsack(items,capacity):
    """Maximum total value of a 0/1 subset under an integer weight limit."""
    _evo_int_args("knapsack",capacity)
    if capacity<0 or _evo_builtins.type(items) is not _evo_builtins.list:
        raise EvoError("knapsack requires a list and nonnegative capacity")
    free=total=scale=0;use=[]
    for item in items:
        if _evo_builtins.type(item) is not _evo_builtins.list or _evo_builtins.len(item)!=2:
            raise EvoError("knapsack items must be [weight,value]")
        w,v=item
        _evo_int_args("knapsack",w,v)
        if w<0 or v<0:raise EvoError("knapsack requires nonnegative weights and values")
        if not w:free+=v
        elif w<=capacity and v:
            use.append((w,v));total+=w;scale=_evo_gcd(scale,w)
    if not use:return free
    if total<=capacity:return free+_evo_builtins.sum(v for _,v in use)
    capacity//=scale
    if capacity>200_000:
        # Keep only nondominated (weight,value) states. This avoids
        # capacity-sized allocations, but worst-case frontier is exponential.
        frontier={0:0}
        for w,v in use:
            w//=scale
            updated=frontier.copy()
            for a,b in frontier.items():
                c=a+w
                if c<=capacity and b+v>updated.get(c,-1):updated[c]=b+v
            frontier={};best=-1
            for c,b in _evo_builtins.sorted(updated.items()):
                if b>best:frontier[c]=b;best=b
        return free+_evo_builtins.max(frontier.values())
    row=[0]*(capacity+1)
    for w,v in use:
        w//=scale
        for c in _evo_builtins.range(capacity,w-1,-1):
            candidate=row[c-w]+v
            if candidate>row[c]:row[c]=candidate
    return free+row[-1]

# First twelve prime bases suffice below 2**64 (Sorenson & Webster).
_evo_prime_bases=(2,3,5,7,11,13,17,19,23,29,31,37)

def isprime(n):
    _evo_int_args("isprime",n)
    if n<2:return False
    for p in _evo_prime_bases:
        if n%p==0:return n==p
    if n>=10000:
        d=n-1;s=0
        while d%2==0:
            s+=1;d//=2
        for a in _evo_prime_bases:
            x=_evo_builtins.pow(a,d,n)
            if x==1 or x==n-1:continue
            for _ in _evo_builtins.range(s-1):
                x=x*x%n
                if x==n-1:break
            else:return False
        if n<2**64:return True
        # Above the proven bound, witnesses reject composites but cannot
        # certify primes. Keep the prior exact (potentially slow) fallback.
    for divisor in _evo_builtins.range(41,math.isqrt(n)+1,2):
        if n%divisor==0:return False
    return True

def primes(n):
    _evo_int_args("primes",n)
    if n<0:raise EvoError("primes requires a nonnegative upper bound")
    if n<3:return []
    # Only odd candidates; index i denotes 2*i+1.
    size=n//2
    flags=_evo_builtins.bytearray(b"\x01")*size
    flags[0]=0
    for p in _evo_builtins.range(3,math.isqrt(n-1)+1,2):
        if flags[p//2]:
            start=p*p//2
            flags[start::p]=b"\x00"*(((size-1-start)//p)+1)
    result=[2]
    result.extend(2*i+1 for i in _evo_builtins.range(1,size) if flags[i])
    return result

def base(value,radix):
    _evo_int_args("base",value,radix)
    if not 2<=radix<=36:raise EvoError("base radix must be in [2,36]")
    # Python's native binary/octal/hex conversion is linear in bit length.
    if radix==2:return _evo_builtins.format(value,"b")
    if radix==8:return _evo_builtins.format(value,"o")
    if radix==16:return _evo_builtins.format(value,"x")
    if value==0:return "0"
    digits="0123456789abcdefghijklmnopqrstuvwxyz"
    negative=value<0
    n=_evo_builtins.abs(value)
    out=[]
    while n:
        n,r=_evo_builtins.divmod(n,radix)
        out.append(digits[r])
    return ("-" if negative else "")+"".join(_evo_builtins.reversed(out))

def reverse(value):
    if _evo_builtins.type(value) not in (_evo_builtins.list,_evo_builtins.str):
        raise EvoError("reverse requires a list or string")
    return value[::-1]

def scan(values,initial,fn):
    if not _evo_builtins.callable(fn):raise EvoError("scan requires a callable")
    acc=initial;result=[]
    for value in values:
        acc=fn(acc,value);result.append(acc)
    return result

# General-purpose algorithm primitives (0.24).
def apply(fn,args):
    if not _evo_builtins.callable(fn) or _evo_builtins.type(args) is not _evo_builtins.list:
        raise EvoError("apply requires a callable and a list of positional arguments")
    return fn(*args)

def rotate(value,k):
    if _evo_builtins.type(value) not in (_evo_builtins.list,_evo_builtins.str):
        raise EvoError("rotate requires a list or string")
    _evo_int_args("rotate",k)
    n=_evo_builtins.len(value)
    if not n:return value[:]
    k%=n
    return value[k:]+value[:k]

def runs(values,fn):
    if not _evo_builtins.callable(fn):raise EvoError("runs requires a callable")
    result=[]
    for value in values:
        if result and fn(result[-1][-1],value):
            result[-1].append(value)
        else:
            result.append([value])
    return result

def diff(values):
    """Consecutive exact differences, rounded once for pairs containing floats."""
    it=_evo_builtins.iter(values)
    try:prev=_evo_builtins.next(it)
    except StopIteration:return []
    prev_kind=_evo_number(prev)
    out=[]
    for value in it:
        kind=_evo_number(value)
        if kind is prev_kind is _evo_builtins.int:
            delta=value-prev
        elif kind is prev_kind is _evo_builtins.float:
            delta=value-prev
            if not _evo_isfinite(delta):raise OverflowError("diff result overflows float")
            if delta==0:delta=0.0
        else:
            delta=_evo_builtins.float(_evo_fraction(value)-_evo_fraction(prev))
        out.append(delta)
        prev,prev_kind=value,kind
    return out

def windows(values,n):
    """Overlapping complete windows, independent shallow lists."""
    _evo_int_args("windows",n)
    if n<=0:raise EvoError("windows requires a positive size")
    if _evo_builtins.type(values) is _evo_builtins.list:
        return [values[i:i+n] for i in _evo_builtins.range(_evo_builtins.len(values)-n+1)]
    buf=_evo_deque();out=[]
    for value in values:
        buf.append(value)
        if _evo_builtins.len(buf)==n:
            out.append(_evo_builtins.list(buf))
            buf.popleft()
    return out

def rle(values):
    """Adjacent equality runs as [first_value,count] pairs."""
    it=_evo_builtins.iter(values)
    try:prev=_evo_builtins.next(it)
    except StopIteration:return []
    out=[[prev,1]]
    for value in it:
        if prev==value:out[-1][1]+=1
        else:out.append([value,1])
        prev=value
    return out

def median(values):
    if _evo_builtins.type(values) is not _evo_builtins.list or not values:
        raise EvoError("median requires a nonempty finite numeric list")
    for value in values:_evo_number(value)
    ordered=_evo_builtins.sorted(values)
    n=_evo_builtins.len(ordered)
    if n%2:return _evo_builtins.float(ordered[n//2])
    return _evo_builtins.float((_evo_fraction(ordered[n//2-1])+_evo_fraction(ordered[n//2]))/2)

def dist2(a,b):
    if (_evo_builtins.type(a) is not _evo_builtins.list or
        _evo_builtins.type(b) is not _evo_builtins.list or
        _evo_builtins.len(a)!=_evo_builtins.len(b)):
        raise EvoError("dist2 requires equal-length numeric lists")
    total=0;shift=0;has_float=False
    for x,y in _evo_builtins.zip(a,b):
        tx,ty=_evo_number(x),_evo_number(y)
        if tx is ty is _evo_builtins.int:
            term=(x-y)**2
            total+=term<<shift if shift else term
        else:
            has_float=True
            xn,xk=_evo_dyadic(x);yn,yk=_evo_dyadic(y)
            k=_evo_builtins.max(xk,yk)
            delta=(xn<<(k-xk))-(yn<<(k-yk))
            k*=2
            if k>shift:total<<=k-shift;shift=k
            total+=delta*delta<<(shift-k)
    return _evo_builtins.float(_evo_fraction(total,1<<shift)) if has_float else total

def occurs(text,needle):
    if _evo_builtins.type(text) is not _evo_builtins.str or _evo_builtins.type(needle) is not _evo_builtins.str:
        raise EvoError("occurs requires two strings")
    return text.count(needle)

# Streaming reductions and general numeric utilities (0.27).
def fib(n):
    _evo_int_args("fib",n)
    if n<0:raise EvoError("fib requires a nonnegative integer")
    a,b=0,1
    for bit in _evo_builtins.bin(n)[2:]:
        c=a*(2*b-a);d=a*a+b*b
        a,b=(c,d) if bit=="0" else (d,c+d)
    return a

def digits(n,radix=10):
    _evo_int_args("digits",n,radix)
    if n<0 or not 2<=radix<=36:
        raise EvoError("digits requires n>=0 and radix in [2,36]")
    if n==0:return [0]
    out=[]
    while n:
        n,r=_evo_builtins.divmod(n,radix)
        out.append(r)
    out.reverse()
    return out

def prod(values):
    # Multiply bounded batches, then merge like a binary carry tree.
    # This avoids repeatedly multiplying a huge integer by one small factor.
    # Binary floats supply exact dyadic factors, with one final rounding.
    batch=1;shift=0;has_float=False;zero=False
    blocks=[];used=0
    kind_of=_evo_builtins.type
    integer,real=_evo_builtins.int,_evo_builtins.float
    for value in values:
        kind=kind_of(value)
        if kind is real and _evo_isfinite(value):
            has_float=True
            if zero:continue
            n,k=_evo_dyadic(value)
            shift+=k
        elif kind is integer:
            if zero:continue
            n=value
        else:
            raise EvoError("array operations require finite numeric scalars, not booleans")
        if not n:
            zero=True;blocks.clear();batch=1;shift=0
            continue
        batch*=n
        used+=1
        if used==64:
            i=0
            while i<_evo_builtins.len(blocks) and blocks[i] is not None:
                batch*=blocks[i];blocks[i]=None;i+=1
            # Cancel available powers of two before storing a block.
            if shift and not batch&1:
                k=_evo_builtins.min(shift,(batch&-batch).bit_length()-1)
                batch>>=k;shift-=k
            if i==_evo_builtins.len(blocks):blocks.append(batch)
            else:blocks[i]=batch
            batch=1;used=0
    if zero:return 0.0 if has_float else 0
    for block in blocks:
        if block is not None:batch*=block
    if not has_float:return batch
    return _evo_builtins.float(_evo_fraction(batch,1<<shift)) if shift else _evo_builtins.float(batch)

def scanmax(values,initial,fn):
    if not _evo_builtins.callable(fn):raise EvoError("scanmax requires a callable")
    acc=initial;seen=False;best=None
    for value in values:
        acc=fn(acc,value)
        if not seen or acc>best:best=acc
        seen=True
    if not seen:raise EvoError("scanmax requires a nonempty iterable")
    return best

def guardfold(values,initial,fn,predicate):
    if not (_evo_builtins.callable(fn) and _evo_builtins.callable(predicate)):
        raise EvoError("guardfold requires two callables")
    acc=initial
    for value in values:
        acc=fn(acc,value)
        if not predicate(acc):return None
    return acc

def maxrun(values,fn):
    if not _evo_builtins.callable(fn):raise EvoError("maxrun requires a callable")
    iterator=_evo_builtins.iter(values)
    try:prev=_evo_builtins.next(iterator)
    except StopIteration:return 0
    best=size=1
    for value in iterator:
        size=size+1 if fn(prev,value) else 1
        if size>best:best=size
        prev=value
    return best

def runheads(values,fn):
    if not _evo_builtins.callable(fn):raise EvoError("runheads requires a callable")
    iterator=_evo_builtins.iter(values)
    try:prev=_evo_builtins.next(iterator)
    except StopIteration:return []
    result=[prev]
    for value in iterator:
        if not fn(prev,value):result.append(value)
        prev=value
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

def _evo_scaled_vector(values):
    # All finite binary float denominators are powers of two. Use one
    # common denominator per vector, avoiding fraction normalization per pair.
    if not _evo_builtins.any(_evo_builtins.type(x) is _evo_builtins.float for x in values):
        return values,0,False
    # Keep numerators and shifts in parallel lists, then scale in place.
    # Avoid a tuple per element and a second output vector.
    nums=[];shifts=[];shift=0
    integer=_evo_builtins.int;kind=_evo_builtins.type
    for x in values:
        if kind(x) is integer:n,k=x,0
        else:n,d=x.as_integer_ratio();k=d.bit_length()-1
        nums.append(n);shifts.append(k)
        if k>shift:shift=k
    for i,k in _evo_builtins.enumerate(shifts):
        if k!=shift:nums[i]<<=shift-k
    return nums,shift,True

def _evo_scaled_dot(a,b):
    av,ak,af=a;bv,bk,bf=b
    total=_evo_builtins.sum(_evo_builtins.map(_evo_operator_mul,av,bv))
    return _evo_scaled_finish(total,ak+bk,af or bf)

def _evo_scaled_finish(total,shift,has_float):
    if has_float:
        return _evo_builtins.float(_evo_fraction(total,1<<shift)) if shift else _evo_builtins.float(total)
    return total

def _evo_matrix_row(left,cols):
    # Sparse row path is useful only when several column products reuse it.
    # Compare zero on already validated, exactly scaled numeric values.
    av,ak,af=left
    n=_evo_builtins.len(av)
    if n>=32 and _evo_builtins.len(cols)>=4 and av.count(0)>=n-n//8:
        entries=[(i,x) for i,x in _evo_builtins.enumerate(av) if x]
        return [_evo_scaled_finish(_evo_builtins.sum(x*bv[i] for i,x in entries),ak+bk,af or bf)
                for bv,bk,bf in cols]
    return [_evo_scaled_dot(left,col) for col in cols]

def _evo_dot(a,b):
    # No vector is reused for this product: keep a streaming exact numerator
    # and one common binary denominator instead of allocating scaled arrays.
    kind=_evo_builtins.type;integer=_evo_builtins.int;real=_evo_builtins.float
    if not (_evo_builtins.any(kind(x) is real for x in a) or
            _evo_builtins.any(kind(y) is real for y in b)):
        return _evo_builtins.sum(_evo_builtins.map(_evo_operator_mul,a,b))
    total=0;shift=0
    for x,y in _evo_builtins.zip(a,b):
        if kind(x) is integer:xn,xk=x,0
        else:xn,d=x.as_integer_ratio();xk=d.bit_length()-1
        if kind(y) is integer:yn,yk=y,0
        else:yn,d=y.as_integer_ratio();yk=d.bit_length()-1
        k=xk+yk
        if k>shift:total<<=k-shift;shift=k
        total+=xn*yn<<(shift-k)
    return _evo_scaled_finish(total,shift,True)

def _evo_matmul(a,b):
    sa,sb=_evo_shape(a),_evo_shape(b)
    if not sa or not sb:
        raise EvoError("@ requires a vector or matrix on both sides")
    if sa[-1]!=sb[0]:
        raise EvoError("@ dimension mismatch")
    if _evo_builtins.len(sa)==1 and _evo_builtins.len(sb)==1:
        return _evo_dot(a,b)
    if _evo_builtins.len(sb)==1:
        right=_evo_scaled_vector(b)
        return [_evo_scaled_dot(_evo_scaled_vector(row),right) for row in a]
    cols=[_evo_scaled_vector(col) for col in _evo_builtins.zip(*b)]
    if _evo_builtins.len(sa)==1:
        left=_evo_scaled_vector(a)
        return _evo_matrix_row(left,cols)
    return [_evo_matrix_row(left,cols) for left in _evo_builtins.map(_evo_scaled_vector,a)]

def _evo_scalar_mul(x,y):
    # Inputs have been checked. Native multiplication is exactly rounded
    # for binary64 operands, including integers exactly representable in it.
    # Fraction semantics make exact zero positive and raise on overflow.
    integer=_evo_builtins.int;kind=_evo_builtins.type
    xi=kind(x) is integer;yi=kind(y) is integer
    if xi and yi:return x*y
    if not x or not y:return 0.0
    if (not xi or x.bit_length()<=53) and (not yi or y.bit_length()<=53):
        z=x*y
        if not _evo_isfinite(z):raise OverflowError("integer division result too large for a float")
        return z
    xn,xk=_evo_dyadic(x);yn,yk=_evo_dyadic(y)
    return _evo_scaled_finish(xn*yn,xk+yk,True)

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
        return _evo_scalar_mul(x,y)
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
def _evo_delimiter(sep):
    if not _evo_builtins.isinstance(sep,_evo_builtins.str) or _evo_builtins.len(sep)!=1 or sep in '\r\n"\0':
        raise EvoError("CSV delimiter must be one character other than quote, newline or NUL")
    return sep

def _evo_columns(columns):
    if not _evo_builtins.isinstance(columns,_evo_builtins.list) or not columns:
        raise EvoError("CSV columns must be a nonempty list")
    if _evo_builtins.any(not _evo_builtins.isinstance(x,_evo_builtins.str) or not x for x in columns):
        raise EvoError("CSV column names must be nonempty strings")
    if _evo_builtins.len(_evo_builtins.set(columns))!=_evo_builtins.len(columns):
        raise EvoError("CSV column names must be unique")
    return columns

def _evo_csv_rows(reader):
    try:
        headers=None;rows=[]
        for values in reader:
            if not values:continue
            if headers is None:
                headers=_evo_columns(values)
            else:
                if _evo_builtins.len(values)!=_evo_builtins.len(headers):
                    raise EvoError(f"CSV row ending on line {reader.line_num} has the wrong number of fields")
                rows.append(_evo_builtins.dict(_evo_builtins.zip(headers,values)))
        return rows
    except _evo_csvlib.Error as exc:raise EvoError(f"CSV: {exc}") from exc

def _evo_csv_parse(text,sep=","):
    sep=_evo_delimiter(sep)
    if not _evo_builtins.isinstance(text,_evo_builtins.str):raise EvoError("CSV input must be text")
    return _evo_csv_rows(_evo_csvlib.reader(_evo_io.StringIO(text.removeprefix("\ufeff"),newline=""),delimiter=sep,strict=True))

def _evo_csv_cell(value):
    kind=_evo_builtins.type(value)
    if kind is _evo_builtins.str:return value
    if value is None:return ""
    if kind is _evo_builtins.bool:return "true" if value else "false"
    if kind is _evo_builtins.int or (kind is _evo_builtins.float and _evo_isfinite(value)):
        return _evo_builtins.str(value)
    raise EvoError("CSV cells must be strings, finite numbers, booleans or null")

def _evo_csv_stringify(rows,columns=None,sep=","):
    sep=_evo_delimiter(sep)
    if not _evo_builtins.isinstance(rows,_evo_builtins.list):
        raise EvoError("CSV rows must be a list of maps")
    if columns is None:
        if not rows:return ""
        if not _evo_builtins.isinstance(rows[0],_evo_builtins.dict):raise EvoError("CSV rows must be maps")
        columns=_evo_builtins.list(rows[0])
    columns=_evo_columns(columns)
    keys=_evo_builtins.set(columns)
    buffer=_evo_io.StringIO(newline="")
    writer=_evo_csvlib.writer(buffer,delimiter=sep,lineterminator="\r\n")
    try:
        writer.writerow(columns)
        for row in rows:
            if not _evo_builtins.isinstance(row,_evo_builtins.dict) or _evo_builtins.set(row)!=keys:
                raise EvoError("CSV row columns must match the header")
            writer.writerow([_evo_csv_cell(row[col]) for col in columns])
        return buffer.getvalue()
    except _evo_csvlib.Error as exc:
        raise EvoError(f"CSV: {exc}") from exc

class _evo_Csv:
    parse=staticmethod(_evo_csv_parse)
    stringify=staticmethod(_evo_csv_stringify)
    @staticmethod
    def read(path,sep=","):
        sep=_evo_delimiter(sep)
        # Keep parsed rows as before, but do not materialize the entire input.
        with _evo_Path(path).open("r",encoding="utf-8-sig",newline="") as stream:
            return _evo_csv_rows(_evo_csvlib.reader(stream,delimiter=sep,strict=True))
    @staticmethod
    def write(path,rows,columns=None,sep=","):
        data=_evo_csv_stringify(rows,columns,sep)
        _evo_Path(path).write_bytes(data.encode("utf-8"))

csv=_evo_Csv()

def _evo_regex_compile(text,pattern):
    if not _evo_builtins.isinstance(text,_evo_builtins.str) or not _evo_builtins.isinstance(pattern,_evo_builtins.str):
        raise EvoError("regex text and pattern must be strings")
    try:return _evo_re.compile(pattern)
    except _evo_re.error as exc:raise EvoError(f"Regex: {exc}") from exc

def _evo_regex_test(text,pattern):
    return _evo_regex_compile(text,pattern).search(text) is not None

class _evo_Rx:
    @staticmethod
    def scan(text,pattern):
        compiled=_evo_regex_compile(text,pattern)
        # findall is a native whole-match scan only without capture groups.
        if not compiled.groups:return compiled.findall(text)
        return [match.group(0) for match in compiled.finditer(text)]
    @staticmethod
    def replace(text,pattern,replacement):
        if not _evo_builtins.isinstance(replacement,_evo_builtins.str):
            raise EvoError("regex replacement must be a string")
        # Escape backslashes so the engine's replacement template represents
        # the same literal text, including backreferences and control escapes.
        return _evo_regex_compile(text,pattern).sub(_evo_builtins.str.replace(replacement,"\\","\\\\"),text)

rx=_evo_Rx()
class _evo_Module:
    def __init__(self,exports):self._evo_exports=exports
    def __getitem__(self,key):return self._evo_exports[key]
    def __getattr__(self,key):
        try:return self._evo_exports[key]
        except KeyError:raise AttributeError(f"module does not export {key!r}") from None

def _evo_module_loader(graph,scope):
    base=scope.copy()
    cache={}
    loading=_evo_builtins.set()
    def load(name):
        if name in cache:return cache[name]
        if name in loading:raise EvoError(f"circular module import: {name}")
        if name not in graph:raise EvoError(f"unknown local module: {name}")
        loading.add(name)
        body,filename,exports=graph[name]
        namespace=base.copy()
        namespace["__name__"]=name
        namespace["_evo_import"]=load
        try:
            _evo_builtins.exec(_evo_builtins.compile(body,filename,"exec"),namespace)
            module=_evo_Module({key:namespace[key] for key in exports if key in namespace})
            cache[name]=module
            return module
        finally:loading.remove(name)
    return load

def _evo_raise(value): raise EvoError(str(value))
def _evo_text(value):
    if value is None: return "null"
    if value is True: return "true"
    if value is False: return "false"
    return str(value)
def _evo_print(*args): print(*(_evo_text(x) for x in args))
