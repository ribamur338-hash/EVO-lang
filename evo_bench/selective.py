"""Small opt-in task-text guide. No model, source execution or answer lookups."""
import re

# The core is always present. Cards describe reusable language features, never
# completed tasks or suggested solutions. Order is part of the frozen prompt.
CORE = """# EVO selective generation reference
Use only supported syntax below; use general loops if no utility fits. Trusted code only; Python-backed, NOT a sandbox. Test behavior.
ASCII identifiers; # comments; 4-space indentation, colon blocks; one statement/line, no semicolons/multiline expressions. true,false,null; strings, [1,2], {"k":1}.
x=1, x+=2, x++, xs[0]=3; zero-based/negative indices, read slices only. Python arithmetic/comparison/and or not; no chained comparisons; a..b half-open. c?yes:no lazy; x??y defaults only null, x!?y lazily catches ordinary errors. Parenthesize mixtures.
f(x)=x*2; fn f(x): then indented return x. Positional args, defaults evaluated once; arrows x=>x+1,(a,b)=>a+b,()=>1. if/elif/else, while, for x in xs:, for i in n: (0..n-1), break,continue,return, print a,b.
len,sum,min,max,abs,round,range,sorted,int,float,str,bool,list,enumerate. List append/index; map get/keys/values/items. + concatenates strings/lists. apply(f,args) calls f with positional list.
"""

# Broad feature-family cues; no IDs, task-category-specific solutions or
# lookup of the benchmark's references/cases. All matching cards are kept.
CARDS = {
    "collections": (
        r"\b(list|lists|integers|arrays|array|arrays|sequence|sequences|items?|elements?|rows?|pairs?|sort\w*|distinct|unique|dedup\w*|filter\w*|map|maps|dictionary|keys?|count\w*|sum\w*|group\w*|merge\w*|flatten\w*|find\w*|first|last)\b",
        "Collections: xs.len,.sum,.asc,.desc,.unique,.flat properties; xs.zip(ys) pairs to shorter length. Implicit it: xs.map(it*2),.filter(it>0),.count(it>0),.any(it>0),.all(it>0),.group(it[0]),.find(it>0),.asc(it[0]),.desc(it[0]),.unique(it[0]). Callback .map(f(it)), not .map(f); no match=null. .sum(expr if predicate) fused; only sum/stats/freq support guards. Ordered stable sort; unique first occurrence.\n"),
    "search_order": (
        r"\b(search\w*|index\w*|rank\w*|largest|smallest|top|merge\w*|sort\w*|equal range)\b",
        "Search/order: indexof(xs,v) first index or -1 (list/string); ascending lists: bsearch(xs,v) first index or -1, bounds(xs,v) half-open equal range. top(xs,k,key=null,largest=true) stable partial sort; merge(a,b,...) stable ascending merge. Sorted inputs unchecked.\n"),
    "graphs": (
        r"\b(graphs?|vertices|vertex|adjacen\w*|breadth.first|depth.first|bfs|dfs|dijkstra|topolog\w*|shortest.path|minimum.hop|reachable)\b",
        "Graphs: directed adjacency map g={vertex:[neighbors]}, int/string vertices; missing keys are sinks. bfs(g,s),dfs(g,s) visit order; hops(g,s) reachable distances by edge count; shortpath(g,s,t) minimum-hop path or null; toposort(g) order or cycle error. dijkstra(g,s) reachable minimum costs; weighted adjacency {vertex:[[neighbor,nonnegative_integer_weight],...]}.\n"),
    "dynamic": (
        r"\b(dynamic programming|memo\w*|combinator\w*|binomial|permutation\w*|combination\w*|subsequence\w*|levenshtein|edit.distance|knapsack|subset.sum|lis|lcs)\b",
        "DP/combinatorics: comb(n,k),perm(n,k) exact counts; memo(f,limit=128) cache pure function (hashable args, null unlimited); lis(xs) strict increasing subsequence length (finite numeric list); lcs(a,b) common subsequence length, editdist(a,b) Levenshtein distance (two lists or two strings); subsetsum(xs,target) boolean exact subset; knapsack(items,capacity) maximum value, items [weight,value] once each. Counts, weights, values, target/capacity nonnegative ints.\n"),
    "statistics": (
        r"\b(statistic\w*|mean|average|frequency|frequencies|histogram\w*|occurrences?|median|quantile\w*|variance|distribution\w*|extrema)\b",
        "Statistics: xs.stats,.freq or .stats(it if predicate),.freq(it if predicate). Stats keys count,sum,min,max,mean; empty min/max/mean=null. Finite numeric inputs (not bool); freq hashable keys. median(xs) nonempty finite numeric list -> float.\n"),
    "sequences": (
        r"\b(sequence\w*|prefix\w*|accumulat\w*|fold\w*|scan\w*|recurr\w*|fib\w*|consecutive|contiguous|adjacent|runs?|rotate\w*|rotation\w*|chunk\w*|partition\w*|window\w*|mask\w*|spans?|run.length|first.difference|consecutive.difference|subarray\w*|balanc\w*|parenthes\w*|merge\w*|reverse\w*|palindrome\w*)\b",
        "Sequences: fold(xs,init,(a,v)=>a+v), scan(xs,init,(a,v)=>a+v) successive accumulators excluding init. chunks(xs,n) positive size, final short group; partition(xs,v=>v>0) -> [yes,no]. rotate(xs,k) left (negative right; list/string; empty stays empty). runs(xs,(a,b)=>a<b) tests adjacent pairs, false starts new group. spans(xs,p=bool) maximal matching [start,end) pairs; diff(xs) adjacent numeric differences; windows(xs,n) full overlapping lists, positive integer n; rle(xs) adjacent equal [value,count]. reverse(list_or_str) copy; strings use Unicode code points. maxrun(xs,pred) longest run length (empty 0); runheads(xs,pred) first item each run. scanmax(xs,init,step) max successive values (nonempty); guardfold(xs,init,step,valid) null on first failed post-update check, else final acc. Eager scans/groups use extra memory.\n"),
    "sets": (
        r"\b(set|sets|union|intersect\w*|differen\w*|common|overlap\w*|distinct|duplicates?|dedup\w*|unique)\b",
        "Ordered sets (hashable elements, first occurrences): a|b union, a&b intersection, a\\b difference, a^b symmetric difference (left-only then right-only).\n"),
    "numbers": (
        r"\b(factorial\w*|gcd|lcm|divisor\w*|multiple\w*|prime\w*|primality|radix|fib\w*|product\w*|base|binary|decimal|digits?|clamp\w*|bounds?|modular|modulus|power\w*|exponent\w*|arithmetic)\b",
        "Numeric: gcd(a,b),lcm(a,b),factorial(n),isprime(n),primes(n) strictly below n,base(x,b) signed lowercase radix 2..36 no prefix. Integer utilities reject bool/float; factorial/primes n>=0. clamp(x,lo,hi) finite numbers, lo<=hi. pow(a,b,m) integer modular power, nonzero modulus. fib(n) exact nonnegative index; digits(n,b=10) nonnegative radix 2..36, zero [0]; prod(xs) finite numeric product, empty 1.\n"),
    "vectors": (
        r"\b(matrix|matrices|vector\w*|transpose\w*|elementwise|dot|distance\w*|tensor\w*|shape\w*|dimension\w*|points?)\b",
        "Arrays: a@b dot/matrix product; a.*b elementwise or scalar multiplication; a.T transpose; a.shape dimensions. Rectangular finite numeric data, not bool; matching dimensions. dist2(a,b) squared distance of equal-length numeric lists.\n"),
    "text": (
        r"\b(text|strings?|characters?|words?|whitespace|case|lowercase|uppercase|trim\w*|split\w*|join\w*|replace\w*|substring\w*|needle|regex|regexp|pattern\w*|palindrome\w*|letters?|vowels?|label\w*|names?|digits?)\b",
        "Text: lower/upper/strip/split/join/replace methods; reverse(s) Unicode code points; occurs(s,needle) literal nonoverlapping count, empty needle len(s)+1. s~pattern,rx.scan(s,p) full nonoverlapping matches,rx.replace(s,p,literal). Python regex escapes.\n"),
    "serialization": (
        r"\b(json|csv|serializ\w*|deserializ\w*|parse\w*|encod\w*|decod\w*|records?|header\w*)\b",
        "Data formats: json.parse(s),json.stringify(x); csv.parse(s),csv.stringify(rows) header-based string cells, optional columns/separator for stringify. CSV default comma, unique nonempty header and consistent row widths.\n"),
    "modules": (
        r"\b(modules?|imports?|helper|multi.file|project\w*)\b",
        'Modules: top-level import name as n (same-dir name.evo, no cycles); n.f(x) or n["sum"](x); public direct top-level assignments/functions exported. import math outside data profile.\n'),
    "contracts": (
        r"\b(contracts?|typed|types?|annotations?|assert\w*|exceptions?|raise|catch|finally|errors?|tests?)\b",
        'Contracts: fn int f(int x,num y=2)=>x; optional prefix types int,float,num,str,bool,list,map,null,fn,any. num=int/float, bool distinct; shallow checks, no conversion. try: / catch e: / finally: indented suites; raise "error"; assert condition[,message]; throws expr; test name: body (test command only).\n'),
    "files": (
        r"\b(files?|filesystem|paths?|disk|read_text|write_text)\b",
        "Files (not data profile): read_text(path),write_text(path,s); json.read/write, csv.read/write. Data profile forbids imports, filesystem/host/reflection names, only approved names/methods; JSON/CSV in memory only.\n"),
}
COMPILED = {name: re.compile(pattern, re.IGNORECASE | re.ASCII) for name, (pattern, _) in CARDS.items()}
# A plain arithmetic/boolean request can use the general core with no cards.
BASIC = re.compile(r"\b(integer|integers|number|numbers|numeric|boolean|true|false|calculate|compute|evaluate|convert|price|amount|quotient|value|values|even|odd)\b", re.I|re.ASCII)
CATEGORIES = frozenset(("algorithms","data","math","modules","text_json","repair","general"))

def select(prompt, category, mode):
    """Return card names and fallback reason; input is public task metadata only."""
    if type(prompt) is not str or not prompt.strip() or len(prompt)>8192:
        return (), "missing_or_large_prompt"
    if type(category) is not str or type(mode) is not str or category not in CATEGORIES or mode not in ("function","project","repair"):
        return (), "unknown_task_shape"
    if mode=="repair" or category=="repair":
        return (), "repair_uses_compact"
    # Generic contract/operations not covered by this subset should retain the
    # broader reference instead of pretending the selector understands them.
    if re.search(r"\b(async|await|thread\w*|concurren\w*|class\w*|database\w*|network\w*|socket\w*|http\w*)\b",prompt,re.I):
        return (), "complex_or_unsupported"
    selected={name for name,pattern in COMPILED.items() if pattern.search(prompt)}
    # Sequence and aggregate cards commonly compose with collection expressions.
    if selected & {"sequences","statistics","sets","vectors","search_order"}:
        selected.add("collections")
    if mode=="project" or category=="modules":
        selected.update(("modules","collections"))
    if len(selected)>=6:
        return (), "many_feature_families"
    if not selected and not BASIC.search(prompt):
        return (), "no_feature_cues"
    return tuple(name for name in CARDS if name in selected), None

def render(prompt,category,mode):
    """Fallback uses full compact text; no hidden cases/references consulted."""
    cards,reason=select(prompt,category,mode)
    if reason:
        from evo_bench.context import guide
        return guide("compact")
    return CORE+"".join(CARDS[name][1] for name in cards)
