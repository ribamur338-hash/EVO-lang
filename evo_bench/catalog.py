"""Public author-curated development set. Not an independent or hidden test set."""
TASKS=[]

def add(cat,id,prompt,ev,py,cases,*,starter=None,module=False):
    mode="repair" if starter else "project" if module else "function"
    task={"id":id,"category":cat,"mode":mode,"prompt":prompt}
    if module:
        task["prompt"]+=" Implement helper.work(x) in helper and call it from main.solve(x)."
        refs={"evo":{"main.evo":"import helper as h\nsolve(x)=x.map(h.work(it))","helper.evo":ev},
              "python":{"main.py":"from helper import work\ndef solve(x):return [work(v) for v in x]","helper.py":py}}
    else:
        refs={"evo":{"main.evo":ev},"python":{"main.py":py}}
    if starter:task["starter"]={"evo":{"main.evo":starter[0]},"python":{"main.py":starter[1]}}
    TASKS.append((task,[{"input":x,"expected":y} for x,y in cases],refs))

def d(id,p,e,y,c):add("data",id,p,e,y,c)
def a(id,p,e,y,c):add("algorithms",id,p,e,y,c)
def m(id,p,e,y,c):add("math",id,p,e,y,c)
def t(id,p,e,y,c):add("text_json",id,p,e,y,c)
def p(id,prompt,e,y,c):add("modules",id,prompt,e,y,c,module=True)
def r(id,prompt,e,y,c,bad):add("repair",id,prompt,e,y,c,starter=bad)

# 25 data operations. All inputs are small JSON values.
d("positive_sum","Sum strictly positive integers in x, a list.","solve(x)=x.sum(it if it>0)","def solve(x):return sum(v for v in x if v>0)",[([],0),([-2,3,4],7),([-1,0],0)])
d("negative_count","Count strictly negative integers in a list.","solve(x)=x.count(it<0)","def solve(x):return sum(v<0 for v in x)",[([],0),([0,-1,-2,3],2),([2,4],0)])
d("mean","Return arithmetic mean as a number; x is a nonempty integer list.","solve(x)=x.sum/x.len","def solve(x):return sum(x)/len(x)",[([2,4],3.0),([1,2],1.5),([-7],-7.0)])
d("size","Return the number of items in a list.","solve(x)=x.len","def solve(x):return len(x)",[([],0),([0,0,0],3),([[1,2]],1)])
d("extrema","Return [minimum,maximum] of a nonempty integer list.","solve(x)=[min(x),max(x)]","def solve(x):return [min(x),max(x)]",[([3,-1,2],[-1,3]),([4],[4,4]),([-9,-2],[-9,-2])])
d("spread","Return maximum minus minimum of a nonempty integer list.","solve(x)=max(x)-min(x)","def solve(x):return max(x)-min(x)",[([4,1,7],6),([0],0),([-5,-2],3)])
d("squared_sum","Return sum of squares of integers in x.","solve(x)=x.sum(it*it)","def solve(x):return sum(v*v for v in x)",[([],0),([-2,3],13),([0,1,1],2)])
d("sort_up","Sort integers ascending, retaining duplicates.","solve(x)=x.asc","def solve(x):return sorted(x)",[([],[]),([3,1,3],[1,3,3]),([-1,-3,0],[-3,-1,0])])
d("sort_down","Sort integers descending, retaining duplicates.","solve(x)=x.desc","def solve(x):return sorted(x,reverse=True)",[([],[]),([1,4,2],[4,2,1]),([-3,0,-1],[0,-1,-3])])
d("unique_order","Remove duplicate strings, retaining first occurrence.","solve(x)=x.unique","def solve(x):return list(dict.fromkeys(x))",[([],[]),(["b","a","b"],["b","a"]),(["",""],[""])])
d("frequency","Return a map of string to frequency.","solve(x)=x.freq","def solve(x):return {v:x.count(v) for v in x}",[([],{}),(["a","b","a"],{"a":2,"b":1}),(["é","é"],{"é":2})])
d("group_length","Group strings by decimal string of their length; preserve member order.","solve(x)=x.group(str(it.len))","def solve(x):\n r={}\n for v in x:r.setdefault(str(len(v)),[]).append(v)\n return r",[([],{}),(["a","bb","c"],{"1":["a","c"],"2":["bb"]}),([""],{"0":[""]})])
d("evens","Keep only even integers, preserving order.","solve(x)=x.filter(it%2==0)","def solve(x):return [v for v in x if v%2==0]",[([],[]),([-2,3,0,4],[-2,0,4]),([1],[])])
d("triple","Multiply each integer by three.","solve(x)=x.map(it*3)","def solve(x):return [v*3 for v in x]",[([],[]),([0,-2,4],[0,-6,12]),([5],[15])])
d("weighted_pairs","Given list of integer pairs [quantity,price], sum quantity times price.","solve(x)=x.sum(it[0]*it[1])","def solve(x):return sum(a*b for a,b in x)",[([],0),([[2,3],[4,5]],26),([[0,99]],0)])
d("row_totals","Return each row's sum; ragged integer rows and empty rows allowed.","solve(x)=x.map(it.sum)","def solve(x):return [sum(v) for v in x]",[([],[]),([[1,2],[],[3]],[3,0,3]),([[-2,2]],[0])])
d("flatten_once","Flatten one level of a list of integer lists.","solve(x)=x.flat","def solve(x):return [v for row in x for v in row]",[([],[]),([[1],[],[2,3]],[1,2,3]),([[],[]],[])])
d("partition_sign","Return [nonnegative integers,negative integers], in input order.","solve(x)=partition(x,v=>v>=0)","def solve(x):return [[v for v in x if v>=0],[v for v in x if v<0]]",[([], [[],[]]),([-1,0,3,-2],[[0,3],[-1,-2]]),([4],[[4],[]])])
d("zip_short","Given [listA,listB], pair elements until the shorter list ends, returning lists of pairs.","solve(x)=x[0].zip(x[1])","def solve(x):return [list(v) for v in zip(*x)]",[([[],[1]],[]),([[1,2],[3]],[[1,3]]),([["a"],[0]], [["a",0]])])
d("union_order","Given two integer lists, return order-preserving union, first occurrences only.","solve(x)=x[0]|x[1]","def solve(x):return list(dict.fromkeys(x[0]+x[1]))",[([[],[]],[]),([[2,1,2],[1,3]],[2,1,3]),([[],[5,5]],[5])])
d("intersection_order","Given two integer lists, return unique common items in first-list order.","solve(x)=x[0]&x[1]","def solve(x):return list(dict.fromkeys(v for v in x[0] if v in x[1]))",[([[],[1]],[]),([[3,2,3,1],[1,3]],[3,1]),([[2],[3]],[])])
d("difference_order","Given two integer lists, return unique first-list items absent from second.","solve(x)=x[0]\\x[1]","def solve(x):return list(dict.fromkeys(v for v in x[0] if v not in x[1]))",[([[1,2,1],[2]],[1]),([[],[]],[]),([[4,4],[]],[4])])
d("symmetric_order","Given two integer lists, return unique left-only then right-only items in input order.","solve(x)=x[0]^x[1]","def solve(x):return list(dict.fromkeys([v for v in x[0] if v not in x[1]]+[v for v in x[1] if v not in x[0]]))",[([[1,2,1],[2,3]],[1,3]),([[],[5,5]],[5]),([[1],[1]],[])])
d("chunk_groups","Given [list,positive size], chunk into consecutive lists, including a short final chunk.","solve(x)=chunks(x[0],x[1])","def solve(x):return [x[0][i:i+x[1]] for i in range(0,len(x[0]),x[1])]",[([[],3],[]),([[1,2,3],2],[[1,2],[3]]),([[1],5],[[1]])])
d("first_above","Given [integer list,threshold], return first element strictly above threshold, or null.","solve(x)=x[0].find(it>x[1])","def solve(x):return next((v for v in x[0] if v>x[1]),None)",[([[],2],None),([[1,5,3],2],5),([[2],2],None)])

# 20 algorithms.
a("factorial","Return factorial of integer x in 0..10.","fn solve(x):\n    r=1\n    for i in 1..(x+1):\n        r*=i\n    return r","def solve(x):\n r=1\n for i in range(1,x+1):r*=i\n return r",[(0,1),(5,120),(3,6)])
a("fibonacci_n","Return Fibonacci number F(x), F(0)=0, F(1)=1, x in 0..20.","fn solve(x):\n    a=0\n    b=1\n    for i in x:\n        c=a+b\n        a=b\n        b=c\n    return a","def solve(x):\n a,b=0,1\n for _ in range(x):a,b=b,a+b\n return a",[(0,0),(7,13),(1,1)])
a("gcd","Given [nonnegative integers a,b], return greatest common divisor; gcd(0,0)=0.","fn solve(x):\n    a=x[0]\n    b=x[1]\n    while b!=0:\n        c=a%b\n        a=b\n        b=c\n    return a","def solve(x):\n a,b=x\n while b:a,b=b,a%b\n return a",[([12,18],6),([0,7],7),([0,0],0)])
a("lcm","Given two positive integers, return least common multiple.","fn solve(x):\n    n=max(x)\n    while n%x[0]!=0 or n%x[1]!=0:\n        n++\n    return n","def solve(x):\n import math\n return math.lcm(*x)",[([4,6],12),([1,7],7),([5,5],5)])
a("prime","Return true if integer x is prime, false otherwise.","fn solve(x):\n    if x<2:\n        return false\n    for i in 2..x:\n        if x%i==0:\n            return false\n    return true","def solve(x):return x>=2 and all(x%i for i in range(2,x))",[(2,True),(9,False),(1,False)])
a("prime_count","Count primes strictly below nonnegative integer x.","fn prime(n):\n    if n<2:\n        return false\n    for i in 2..n:\n        if n%i==0:\n            return false\n    return true\nsolve(x)=list(range(x)).count(prime(it))","def solve(x):return sum(n>=2 and all(n%i for i in range(2,n)) for n in range(x))",[(0,0),(10,4),(3,1)])
a("palindrome","Return whether a string reads identically forward and backward; case sensitive.","fn solve(x):\n    for i in x.len:\n        if x[i]!=x[-1-i]:\n            return false\n    return true","def solve(x):return x==x[::-1]",[("",True),("abba",True),("Abba",False)])
a("binary_digits","Return base-2 digits of a nonnegative integer as a string, without prefix.","fn solve(x):\n    if x==0:\n        return \"0\"\n    s=\"\"\n    while x>0:\n        s=str(x%2)+s\n        x=x//2\n    return s","def solve(x):return bin(x)[2:]",[(0,"0"),(6,"110"),(1,"1")])
a("digit_sum","Return decimal digit sum of a nonnegative integer.","solve(x)=list(str(x)).sum(int(it))","def solve(x):return sum(map(int,str(x)))",[(0,0),(1203,6),(999,27)])
a("digit_product","Return decimal digit product of a nonnegative integer.","solve(x)=fold(list(str(x)),1,(a,v)=>a*int(v))","def solve(x):\n r=1\n for v in str(x):r*=int(v)\n return r",[(0,0),(234,24),(101,0)])
a("rotate_left","Given [list,k] with k>=0, rotate left by k modulo length; empty returns empty.","fn solve(x):\n    a=x[0]\n    if a.len==0:\n        return a\n    k=x[1]%a.len\n    return a[k:]+a[:k]","def solve(x):\n a,k=x\n if not a:return a\n k%=len(a)\n return a[k:]+a[:k]",[([[],2],[]),([[1,2,3],4],[2,3,1]),([[5],0],[5])])
a("prefix_sums","Return inclusive prefix sums of integer list.","fn solve(x):\n    r=[]\n    s=0\n    for v in x:\n        s+=v\n        r.append(s)\n    return r","def solve(x):\n import itertools\n return list(itertools.accumulate(x))",[([],[]),([1,-2,3],[1,-1,2]),([0,0],[0,0])])
a("max_subarray","Return maximum sum of a nonempty contiguous subarray; x is nonempty.","fn solve(x):\n    s=x[0]\n    b=s\n    for v in x[1:]:\n        s=max(v,s+v)\n        b=max(b,s)\n    return b","def solve(x):\n s=b=x[0]\n for v in x[1:]:s=max(v,s+v);b=max(b,s)\n return b",[([-4,-2],-2),([1,-3,4,2,-1],6),([0],0)])
a("second_largest","Return second-largest distinct integer, or null if fewer than two distinct values.","solve(x)=x.unique.desc[1]!?null","def solve(x):\n s=sorted(set(x),reverse=True)\n return s[1] if len(s)>1 else None",[([],None),([5,5],None),([4,8,4,1],4)])
a("first_index","Given [list,target], return first zero-based index of target or -1.","solve(x)=x[0].index(x[1])!?-1","def solve(x):return x[0].index(x[1]) if x[1] in x[0] else -1",[([[],1],-1),([[8,3,8],8],0),([[1,2],3],-1)])
a("longest_run","Return length of longest strictly increasing contiguous run; empty gives 0.","fn solve(x):\n    if x.len==0:\n        return 0\n    n=1\n    b=1\n    for i in 1..x.len:\n        n=x[i]>x[i-1]?n+1:1\n        b=max(b,n)\n    return b","def solve(x):\n if not x:return 0\n b=n=1\n for i in range(1,len(x)):\n  n=n+1 if x[i]>x[i-1] else 1\n  b=max(b,n)\n return b",[([],0),([1,2,2,3,4],3),([4,3],1)])
a("fizzbuzz","Return strings for 1 through x: FizzBuzz for multiples of 15, Fizz for 3, Buzz for 5, otherwise decimal number.","solve(x)=list(1..(x+1)).map(it%15==0?\"FizzBuzz\":it%3==0?\"Fizz\":it%5==0?\"Buzz\":str(it))","def solve(x):return ['FizzBuzz' if i%15==0 else 'Fizz' if i%3==0 else 'Buzz' if i%5==0 else str(i) for i in range(1,x+1)]",[(0,[]),(5,["1","2","Fizz","4","Buzz"]),(3,["1","2","Fizz"])])
a("balanced_parens","Return whether a string containing only parentheses is balanced.","fn solve(x):\n    n=0\n    for c in x:\n        n+=c==\"(\"?1:-1\n        if n<0:\n            return false\n    return n==0","def solve(x):\n n=0\n for c in x:\n  n+=1 if c=='(' else -1\n  if n<0:return False\n return n==0",[("",True),("(())",True),(")(",False)])
a("adjacent_dedup","Remove adjacent duplicate integers, retaining nonadjacent repetitions.","fn solve(x):\n    r=[]\n    for v in x:\n        if r.len==0 or r[-1]!=v:\n            r.append(v)\n    return r","def solve(x):return [v for i,v in enumerate(x) if i==0 or v!=x[i-1]]",[([],[]),([1,1,2,1],[1,2,1]),([0,0],[0])])
a("merge_sorted","Given two ascending integer lists, return their sorted merge retaining duplicates.","solve(x)=(x[0]+x[1]).asc","def solve(x):return sorted(x[0]+x[1])",[([[],[]],[]),([[1,3],[2,3]],[1,2,3,3]),([[],[-1]],[-1])])

# 15 mathematics tasks.
m("clamp_bounds","Given [value,lower,upper] with lower<=upper, clamp to bounds.","solve(x)=clamp(x[0],x[1],x[2])","def solve(x):return min(x[2],max(x[1],x[0]))",[([5,0,3],3),([-2,0,3],0),([2,0,3],2)])
m("dot","Given two equal-length integer vectors, return dot product.","solve(x)=x[0]@x[1]","def solve(x):return sum(a*b for a,b in zip(*x))",[([[],[]],0),([[1,2],[3,4]],11),([[-2],[5]],-10)])
m("transpose","Transpose a nonempty rectangular integer matrix with nonempty rows.","solve(x)=x.T","def solve(x):return [list(v) for v in zip(*x)]",[([[1,2],[3,4]],[[1,3],[2,4]]),([[3]],[[3]]),([[1,2,3]],[[1],[2],[3]])])
m("elementwise","Given two equal-length integer vectors, multiply elementwise.","solve(x)=x[0].*x[1]","def solve(x):return [a*b for a,b in zip(*x)]",[([[],[]],[]),([[2,3],[4,5]],[8,15]),([[-1],[3]],[-3])])
m("matrix_product","Given two compatible nonempty rectangular integer matrices, return matrix product.","solve(x)=x[0]@x[1]","def solve(x):return [[sum(a*b for a,b in zip(row,col)) for col in zip(*x[1])] for row in x[0]]",[([[[1,2]],[[3],[4]]],[[11]]),([[[1]],[[2,3]]],[[2,3]]),([[[1,0],[0,1]],[[3,4],[5,6]]],[[3,4],[5,6]])])
m("arithmetic_series","Given [first,step,n>=0], sum n terms of arithmetic progression.","solve(x)=x[2]*(2*x[0]+(x[2]-1)*x[1])//2","def solve(x):return x[2]*(2*x[0]+(x[2]-1)*x[1])//2",[([1,2,4],16),([7,3,0],0),([5,-1,3],12)])
m("distance_squared","Given two 2D integer points, return squared Euclidean distance.","solve(x)=(x[0][0]-x[1][0])**2+(x[0][1]-x[1][1])**2","def solve(x):return sum((a-b)**2 for a,b in zip(*x))",[([[0,0],[3,4]],25),([[1,1],[1,1]],0),([[-1,2],[2,2]],9)])
m("discount_floor","Given [nonnegative cents,percent 0..100], return floor of price after discount.","solve(x)=x[0]*(100-x[1])//100","def solve(x):return x[0]*(100-x[1])//100",[([199,10],179),([100,100],0),([5,0],5)])
m("median","Return median of nonempty integer list as floating-point number, including odd lengths.","fn solve(x):\n    a=x.asc\n    n=a.len\n    return (a[(n-1)//2]+a[n//2])/2","def solve(x):\n a=sorted(x);n=len(a)\n return (a[(n-1)//2]+a[n//2])/2",[([3,1,2],2.0),([1,4],2.5),([-1],-1.0)])
m("parity","Return 0 for even integer, 1 for odd integer.","solve(x)=x%2","def solve(x):return x%2",[(0,0),(-3,1),(10,0)])
m("polynomial","Given [a,b,c,t], evaluate a*t*t+b*t+c.","solve(x)=x[0]*x[3]**2+x[1]*x[3]+x[2]","def solve(x):return x[0]*x[3]**2+x[1]*x[3]+x[2]",[([1,2,3,4],27),([0,0,9,1],9),([2,-1,0,-2],10)])
m("rect_overlap","Given two rectangles [left,bottom,right,top], return overlap area; ordered integer endpoints.","solve(x)=max(0,min(x[0][2],x[1][2])-max(x[0][0],x[1][0]))*max(0,min(x[0][3],x[1][3])-max(x[0][1],x[1][1]))","def solve(x):return max(0,min(x[0][2],x[1][2])-max(x[0][0],x[1][0]))*max(0,min(x[0][3],x[1][3])-max(x[0][1],x[1][1]))",[([[0,0,3,3],[1,1,4,4]],4),([[0,0,1,1],[1,1,2,2]],0),([[0,0,2,2],[0,0,2,2]],4)])
m("leap_year","Return Gregorian leap-year status for positive integer year.","solve(x)=x%400==0 or (x%4==0 and x%100!=0)","def solve(x):return x%400==0 or (x%4==0 and x%100!=0)",[(2000,True),(1900,False),(2024,True)])
m("ceil_div","Given [nonnegative numerator,positive denominator], return integer ceiling of division.","solve(x)=(x[0]+x[1]-1)//x[1]","def solve(x):return (x[0]+x[1]-1)//x[1]",[([7,3],3),([0,3],0),([8,4],2)])
m("mod_power","Given [integer base,nonnegative small exponent,positive modulus], return modular power.","solve(x)=x[0]**x[1]%x[2]","def solve(x):return pow(*x)",[([2,5,7],4),([3,0,2],1),([-2,3,5],2)])

# 15 text / JSON tasks.
t("lowercase","Convert a string to lowercase.","solve(x)=x.lower()","def solve(x):return x.lower()",[("ABC","abc"),("Été","été"),("","")])
t("uppercase","Convert a string to uppercase.","solve(x)=x.upper()","def solve(x):return x.upper()",[("abc","ABC"),("é","É"),("","")])
t("substring_count","Given [text,nonempty needle], count nonoverlapping exact occurrences.","solve(x)=x[0].split(x[1]).len-1","def solve(x):return x[0].count(x[1])",[ (["aaaa","aa"],2),(["abc","z"],0),(["","a"],0)])
t("words","Split text on whitespace, dropping empty parts.","solve(x)=x.split()","def solve(x):return x.split()",[(" a  b ",["a","b"]),("",[]),("a\tb",["a","b"])])
t("trim","Remove leading and trailing whitespace.","solve(x)=x.strip()","def solve(x):return x.strip()",[(" a ","a"),("\t\n",""),("a b","a b")])
t("replace_literal","Given [text,nonempty old,new], replace all literal occurrences.","solve(x)=x[0].replace(x[1],x[2])","def solve(x):return x[0].replace(x[1],x[2])",[ (["a.a",".","-"],"a-a"),(["aaa","a","X"],"XXX"),(["x","z",""],"x")])
t("join_separator","Given [separator,list of strings], join the strings.","solve(x)=x[0].join(x[1])","def solve(x):return x[0].join(x[1])",[([",",["a","b"]],"a,b"),(["-",[]],""),(["",["a","b"]],"ab")])
t("csv_rows","Parse comma CSV with unique header and well-formed rows into list of string-valued maps; empty input gives [].","solve(x)=csv.parse(x)","def solve(x):\n import csv,io\n return list(csv.DictReader(io.StringIO(x)))",[("a,b\n1,2\n",[{"a":"1","b":"2"}]),("",[]),('name,n\n"a,b",7\n',[{"name":"a,b","n":"7"}])])
t("json_parse","Parse a valid JSON string and return the resulting value.","solve(x)=json.parse(x)","def solve(x):\n import json\n return json.loads(x)",[('{"a":[1,true]}',{"a":[1,True]}),("null",None),('"hello"',"hello")])
t("json_default","Given a map, return key 'name' or 'unknown' if key missing; preserve explicit null.","solve(x)=x.get(\"name\",\"unknown\")","def solve(x):return x.get('name','unknown')",[({}, "unknown"),({"name":None},None),({"name":""},"")])
t("vowel_count","Count ASCII vowels a,e,i,o,u in text, case-insensitive.","solve(x)=list(x.lower()).count(it in \"aeiou\")","def solve(x):return sum(c in 'aeiou' for c in x.lower())",[("AbE",2),("",0),("rhythm",0)])
t("reverse_text","Reverse a string by Unicode code points.","fn solve(x):\n    s=\"\"\n    for c in x:\n        s=c+s\n    return s","def solve(x):return x[::-1]",[("abc","cba"),("", ""),("éa","aé")])
t("sorted_keys","Return sorted string keys of a map.","solve(x)=sorted(x.keys())","def solve(x):return sorted(x)",[({},[]),({"b":1,"a":2},["a","b"]),({"z":0},["z"])])
t("digit_runs","Return all maximal runs of ASCII digits in text.","solve(x)=rx.scan(x,\"[0-9]+\")","def solve(x):\n import re\n return re.findall('[0-9]+',x)",[("ab12c3",["12","3"]),("",[]),("x٠9",["9"])])
t("normalize_spaces","Collapse whitespace runs to one ASCII space; remove outer whitespace.","solve(x)=\" \".join(x.split())","def solve(x):return ' '.join(x.split())",[(" a\t b ","a b"),("", ""),("x\ny","x y")])

# 15 actual two-file exercises: helper handles one item, main maps it.
p("module_invoice","For each [quantity,unit cents] item, return line price, as a list.","work(x)=x[0]*x[1]","def work(x):return x[0]*x[1]",[([],[]),([[2,50],[3,100]],[100,300]),([[0,99]],[0])])
p("module_temperature","Convert each integer Celsius temperature to Fahrenheit as a float.","work(x)=x*9/5+32","def work(x):return x*9/5+32", [([],[]),([0,100],[32.0,212.0]),([-40],[-40.0])])
p("module_inventory","For each [stock,reorder threshold], return whether stock is below threshold.","work(x)=x[0]<x[1]","def work(x):return x[0]<x[1]",[([],[]),([[2,3],[3,3]],[True,False]),([[4,0]],[False])])
p("module_duration","Convert each nonnegative minute count to [whole hours,remaining minutes].","work(x)=[x//60,x%60]","def work(x):return [x//60,x%60]",[([],[]),([0,61],[[0,0],[1,1]]),([120],[[2,0]])])
p("module_tax","For each nonnegative cents amount return cents including 21% tax rounded down.","work(x)=x*121//100","def work(x):return x*121//100",[([],[]),([100,99],[121,119]),([0],[0])])
p("module_shipping","For each order amount in cents, return 0 shipping if >=5000, otherwise 499.","work(x)=x>=5000?0:499","def work(x):return 0 if x>=5000 else 499",[([],[]),([4999,5000],[499,0]),([0],[499])])
p("module_net","For each [gross,fee] cents pair, return gross minus fee.","work(x)=x[0]-x[1]","def work(x):return x[0]-x[1]",[([],[]),([[100,10],[5,8]],[90,-3]),([[0,0]],[0])])
p("module_grade","For each integer score return 'pass' if >=60, else 'fail'.","work(x)=x>=60?\"pass\":\"fail\"","def work(x):return 'pass' if x>=60 else 'fail'",[([],[]),([59,60,99],["fail","pass","pass"]),([0],["fail"])])
p("module_padding","For each nonnegative integer smaller than 100, return two-digit decimal string.","work(x)=x<10?\"0\"+str(x):str(x)","def work(x):return str(x).zfill(2)",[([],[]),([0,9,10],["00","09","10"]),([99],["99"])])
p("module_trim_label","For each text label, strip whitespace and lowercase.","work(x)=x.strip().lower()","def work(x):return x.strip().lower()",[([],[]),([" A ","B"],["a","b"]),([" "],[""])])
p("module_stock_value","For each map with 'qty' and 'price', return their integer product.","work(x)=x[\"qty\"]*x[\"price\"]","def work(x):return x['qty']*x['price']",[([],[]),([{"qty":2,"price":4},{"qty":0,"price":9}],[8,0]),([{"qty":3,"price":1}],[3])])
p("module_fullname","For each [first,last] string pair, return first and last separated by one space.","work(x)=x[0]+\" \"+x[1]","def work(x):return x[0]+' '+x[1]",[([],[]),([["Ada","Lovelace"]],["Ada Lovelace"]),([["A","B"],["C","D"]],["A B","C D"])])
p("module_point","For each [x,y] integer point return Manhattan distance from origin.","work(x)=abs(x[0])+abs(x[1])","def work(x):return abs(x[0])+abs(x[1])",[([],[]),([[-2,3],[0,0]],[5,0]),([[4,-1]],[5])])
p("module_balance","For each [income,cost] return map with 'net' and boolean 'profit' (strictly positive).","work(x)={\"net\":x[0]-x[1],\"profit\":x[0]>x[1]}","def work(x):return {'net':x[0]-x[1],'profit':x[0]>x[1]}",[([],[]),([[5,2],[1,1]],[{"net":3,"profit":True},{"net":0,"profit":False}]),([[1,3]],[{"net":-2,"profit":False}])])
p("module_level","For each integer score return 'high' if >=80, 'mid' if >=50, otherwise 'low'.","work(x)=x>=80?\"high\":x>=50?\"mid\":\"low\"","def work(x):return 'high' if x>=80 else 'mid' if x>=50 else 'low'",[([],[]),([49,50,79,80],["low","mid","mid","high"]),([100],["high"])])

# 10 distinct bug-fixing tasks; starter is intentionally wrong.
r("repair_off_by_one","Fix starter: return sum of integers 1 through x inclusive, x>=0.","solve(x)=list(1..(x+1)).sum","def solve(x):return sum(range(1,x+1))",[(0,0),(4,10),(1,1)],("solve(x)=list(1..x).sum","def solve(x):return sum(range(1,x))"))
r("repair_null","Fix starter: return x unless null, then 7; preserve false/zero/empty.","solve(x)=x??7","def solve(x):return 7 if x is None else x",[(None,7),(0,0),(False,False)],("solve(x)=x or 7","def solve(x):return x or 7"))
r("repair_boundary","Fix starter: return true if x is at least 18.","solve(x)=x>=18","def solve(x):return x>=18",[(17,False),(18,True),(19,True)],("solve(x)=x>18","def solve(x):return x>18"))
r("repair_empty","Fix starter: return maximum integer or null for empty list.","solve(x)=max(x)!?null","def solve(x):return max(x) if x else None",[([],None),([-5,-2],-2),([0],0)],("solve(x)=max(x)","def solve(x):return max(x)"))
r("repair_divisor","Fix starter: integer quotient for [a,b] integer inputs with nonzero b.","solve(x)=x[0]//x[1]","def solve(x):return x[0]//x[1]",[([7,2],3),([-7,2],-4),([0,3],0)],("solve(x)=x[0]/x[1]","def solve(x):return x[0]/x[1]"))
r("repair_sign","Fix starter: return absolute difference between two integers.","solve(x)=abs(x[0]-x[1])","def solve(x):return abs(x[0]-x[1])",[([2,5],3),([5,2],3),([1,1],0)],("solve(x)=x[0]-x[1]","def solve(x):return x[0]-x[1]"))
r("repair_order","Fix starter: sort strings ascending without removing duplicates.","solve(x)=x.asc","def solve(x):return sorted(x)",[([],[]),(["b","a","a"],["a","a","b"]),(["Z","a"],["Z","a"])],("solve(x)=x.unique.asc","def solve(x):return sorted(set(x))"))
r("repair_logic","Fix starter: boolean true only if x is between 1 and 10 inclusive.","solve(x)=x>=1 and x<=10","def solve(x):return x>=1 and x<=10",[(0,False),(10,True),(11,False)],("solve(x)=x>=1 or x<=10","def solve(x):return x>=1 or x<=10"))
r("repair_index","Fix starter: return final item of a nonempty list.","solve(x)=x[-1]","def solve(x):return x[-1]",[([7],7),([1,2],2),(["a","b","c"],"c")],("solve(x)=x[0]","def solve(x):return x[0]"))
r("repair_missing_key","Fix starter: return value at key 'n' in map, default 0 when key absent.","solve(x)=x.get(\"n\",0)","def solve(x):return x.get('n',0)",[({},0),({"n":5},5),({"n":None},None)],("solve(x)=x[\"n\"]","def solve(x):return x['n']"))
