"""Opt-in low-token reference; same public cue selector as selective.

No reference/case lookups. Keep the complete compact fallback for unknown
or unsupported requests; a repair receives all lean feature cards.
"""
from evo_bench.selective import select,CARDS

CORE="""EVO: only supported syntax; general loops if needed. Trusted code, NOT a sandbox. Test.
ASCII names, # comments, 4-space indent, colon blocks; one statement/line, no semicolons/multiline expressions. true,false,null; strings,[1,2],{"k":1}.
x=1,x+=2,x++,xs[0]=3; zero/negative indices, read slices only. Python operators (no chained comparisons); a..b excludes b; c?y:n lazy; x??y defaults null only, x!?y lazily catches errors. Parenthesize mixtures.
f(x)=x*2; fn f(x): indented body; positional args/defaults once; arrows x=>x+1,(a,b)=>a+b,()=>1; lexical closures. if/elif/else,while,for x in xs:,for i in n: (0..n-1),break,continue,return,print a,b.
len,sum,min,max,abs,round,range,sorted,int,float,str,bool,list,enumerate; append,index,get,keys,values,items. + concatenates. apply(f,args) positional list.
"""

# Canonical syntax and key domain restrictions; no task-specific solutions.
TEXT={
 "collections":"Collections: xs.len,.sum,.asc,.desc,.unique,.flat; xs.zip(ys) short pairs. Implicit it: .map(it*2),.filter(it>0),.count(it>0),.any(it>0),.all(it>0),.group(it[0]),.find(it>0),.asc(it[0]),.desc(it[0]),.unique(it[0]); callback .map(f(it)), not .map(f). find absent=null; stable order, unique first. .sum(expr if predicate) fused; only sum/stats/freq support guards.\n",
 "search_order":"indexof(xs,v) first index or -1 (list/string); ascending lists: bsearch(xs,v) first index or -1,bounds(xs,v) [lower,upper). top(xs,k,key=null,largest=true) stable ordered partial selection; merge(a,b,...) ascending merge. Sorted inputs unchecked.\n",
 "graphs":"Directed adjacency g={vertex:[neighbors]}, int/string IDs, missing keys sinks. bfs(g,s),dfs(g,s) visit order; hops(g,s) reachable distances; shortpath(g,s,t) minimum-hop path or null; toposort(g) order or cycle error; dijkstra(g,s) minimum reachable costs, edges [neighbor,nonnegative_int_weight].\n",
 "dynamic":"comb(n,k),perm(n,k) exact counts; memo(f,limit=128) pure callable, hashable args, null unlimited; lis(xs) strict increasing subsequence length, finite numbers; lcs(a,b) common subsequence length, editdist(a,b) Levenshtein (two lists or two strings); subsetsum(xs,target) bool; knapsack(items,capacity) max value, [weight,value] once/item. Nonnegative int counts/weights/values/target/capacity.\n",
 "statistics":"xs.stats/.freq, or .stats(it if predicate)/.freq(it if predicate). stats count,sum,min,max,mean; empty min/max/mean=null; finite numbers not bool, freq hashable keys. median(xs) nonempty finite numeric list -> float.\n",
 "sequences":"fold(xs,init,(a,v)=>a+v),scan(xs,init,step) prefixes excluding init; chunks(xs,n) positive size, final short; partition(xs,pred) -> [yes,no]. rotate(xs,k) left (negative right; list/string); runs(xs,(a,b)=>a<b) adjacent groups; spans(xs,p=bool) maximal matching [start,end) pairs; diff(xs) adjacent numeric differences; windows(xs,n) full overlapping lists, positive integer n; rle(xs) adjacent equal [value,count]. reverse(list_or_str); maxrun(xs,pred) longest run length, empty 0; runheads(xs,pred) first each run. scanmax(xs,init,step) max successive fold values, nonempty; guardfold(xs,init,step,valid) null on first failed post-update check, else final acc.\n",
 "sets":"Ordered sets, hashable first occurrences: a|b union,a&b intersection,a\\b difference,a^b symmetric difference (left-only then right-only).\n",
 "numbers":"gcd(a,b),lcm(a,b),factorial(n),isprime(n),primes(n) below n,base(x,b) signed lowercase radix 2..36; integers not bool, factorial/primes n>=0. clamp(x,lo,hi) finite lo<=hi; pow(a,b,m) modular. fib(n) exact nonnegative index; digits(n,b=10) nonnegative radix 2..36, zero [0]; prod(xs) finite numeric product, empty 1.\n",
 "vectors":"a@b dot/matrix product,a.*b elementwise or scalar,a.T transpose,a.shape dimensions; rectangular finite numeric arrays not bool, matching dimensions. dist2(a,b) squared distance equal-length lists.\n",
 "text":"String lower/upper/strip/split/join/replace; reverse(s) code points; occurs(s,needle) literal nonoverlap, empty needle len(s)+1. s~pattern,rx.scan(s,p) full matches,rx.replace(s,p,literal); Python regex.\n",
 "serialization":"json.parse(s),json.stringify(x); csv.parse(s),csv.stringify(rows) header-based string cells, optional columns/separator, unique nonempty header and consistent widths.\n",
 "modules":"Top-level import name as n (same-dir name.evo, no cycles); n.f(x) or n[\"sum\"](x); public direct top-level definitions exported. import math outside data profile.\n",
 "contracts":"fn int f(int x,num y=2)=>x; optional prefix parameter/result types int,float,num,str,bool,list,map,null,fn,any. num=int/float, bool distinct; shallow checks no conversion. try:/catch e:/finally: separate indented suites, e error text. raise \"error\"; assert condition[,message]; throws expr; test name: body (test command only).\n",
 "files":"Outside data profile: read_text(path),write_text(path,s),json.read/write,csv.read/write. Data profile: no imports/file/host/reflection names, only approved names/methods, JSON/CSV in memory.\n",
}
assert TEXT.keys()==CARDS.keys()

def render(prompt,category,mode):
    cards,reason=select(prompt,category,mode)
    if reason=="repair_uses_compact":
        return CORE+"".join(TEXT.values())
    if reason:
        from evo_bench.context import guide
        return guide("compact")
    return CORE+"".join(TEXT[name] for name in cards)
