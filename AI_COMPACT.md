# EVO compact generation reference
Use only supported syntax. Trusted source only; EVO is Python-backed, NOT a sandbox. Test behavior.
## Core
UTF-8; ASCII identifiers; # comments; spaces, 4-space indent, colon blocks; one statement/line, no semicolons/multiline expressions. true,false,null; quoted strings; [1,2], {"k":1}.
Assignments x=1, x+=2, x++, xs[0]=3, m["k"]=2. Zero-based, negative indices and read slices; no field/slice writes.
Python arithmetic/comparison/and or not (no chained comparisons); a..b half-open. c?yes:no lazy; x??y defaults only null (errors propagate); x!?y lazily catches ordinary errors. Parenthesize mixtures.
f(x)=x*2; fn f(x): then indented return x. Defaults evaluated once; positional args only; arrows x=>x+1,(a,b)=>a+b,()=>1; lexical closures. if/elif/else, while, for x in xs:, for i in n: (0..n-1), break,continue,return, print a,b.
len,sum,min,max,abs,round,range,sorted,int,float,str,bool,list. List append/index; map get/keys/values/items. + concatenates strings/lists. apply(f,args) calls f with positional list.
## Collections
xs.len, .sum, .stats, .freq, .asc, .desc, .unique, .flat properties; xs.zip(ys). Implicit it: xs.map(it*2), .filter(it>0), .count(it>0), .any(it>0), .all(it>0), .group(it[0]), .find(it>0), .asc(it[0]), .desc(it[0]), .unique(it[0]). Callback .map(f(it)), not .map(f). find absent=null. .sum(expr), .stats(expr), .freq(expr) optionally expr if predicate (only these three). stats keys count,sum,min,max,mean; empty min/max/mean=null. Ordered sets a|b,a&b,a\b,a^b. fold(xs,init,(a,v)=>a+v), scan(xs,init,(a,v)=>a+v) (prefix accumulators, excludes init), chunks(xs,n), partition(xs,v=>v>0) -> [yes,no]. rotate(xs,k) left (negative right; list/string), runs(xs,(a,b)=>a<b) groups adjacent items. maxrun(xs,pred) longest run length (empty 0); runheads(xs,pred) first item each run; original adjacent pairs. scanmax(xs,init,step) max successive fold values excluding init (nonempty); guardfold(xs,init,step,valid) null on first failed post-update check, otherwise final accumulator.
indexof(xs,v) first index or -1 (list/string); bsearch(xs,v) first index or -1, bounds(xs,v) half-open equal range (ascending lists, unchecked). top(xs,k,key=null,largest=true) stable ordered partial selection; merge(a,b,...) stable sorted merge (ascending inputs).
## Graphs
Graphs: directed adjacency map g={vertex:[neighbors]}, int/string vertices; missing keys are sinks. bfs(g,s),dfs(g,s) visit order; hops(g,s) reachable distances by edge count; shortpath(g,s,t) minimum-hop path or null; toposort(g) order or cycle error. dijkstra(g,s) reachable minimum costs; weighted adjacency {vertex:[[neighbor,nonnegative_integer_weight],...]}.
## Dynamic programming
DP/combinatorics: comb(n,k),perm(n,k) exact counts; memo(f,limit=128) cache pure function (hashable args, null unlimited); lis(xs) strict increasing subsequence length (finite numeric list); lcs(a,b) common subsequence length, editdist(a,b) Levenshtein distance (two lists or two strings); subsetsum(xs,target) boolean exact subset; knapsack(items,capacity) maximum value, items [weight,value] once each. Counts, weights, values, target/capacity nonnegative ints.
## Numeric
gcd(a,b),lcm(a,b),factorial(n),isprime(n),primes(n) (strictly below n),base(x,b) (signed lowercase radix 2..36, no prefix),clamp(x,lo,hi). Integer utilities reject bool/float; factorial/primes n>=0. a@b dot/matrix product; a.*b elementwise or scalar multiplication; a.T transpose; a.shape dimensions; rectangular finite numeric arrays, matching dimensions. median(xs) nonempty finite numeric list -> float; dist2(a,b) squared distance equal-length numeric lists; pow(a,b,m) modular power. fib(n) nonnegative exact index; digits(n,b=10) nonnegative radix 2..36 (zero [0]); prod(xs) finite numeric product, empty 1.
## Text
reverse(list_or_str); string lower/upper/strip/split/join/replace. occurs(s,needle) literal nonoverlapping count; empty needle len(s)+1. json.parse(s),json.stringify(x); csv.parse(s),csv.stringify(rows) (cells strings, optional column order/separator). s~pattern,rx.scan(s,p),rx.replace(s,p,literal).
## Modules
Top-level import name as n (same-dir name.evo, no cycles); n.f(x) or n["sum"](x); public top-level assignments/functions exported. import math outside data profile. json.read/write, csv.read/write, read_text/write_text only outside data profile.
## Contracts and errors
fn int f(int x,num y=2)=>x; optional prefix parameter/result types int,float,num,str,bool,list,map,null,fn,any. num=int/float, bool distinct; shallow checks on call/return, no conversion.
try: body; catch e: body (e=error text); finally: optional body. raise "error". assert condition[,message]; throws expr; test name: body (test command only). Blocks on separate indented lines.
Data profile forbids imports, file/host/reflection names, only approved names/methods; memory JSON/CSV only; not security isolation. External isolation for untrusted code.
