# EVO 0.14 quick guide
EVO compiles to Python 3.10+. Use trusted code only. Read AI_GUIDE.md for full semantics. No invented commands.
- UTF-8; ASCII identifiers; # comments; 4-space indentation, colon blocks, one statement per line. No semicolons. Literals true,false,null; strings in quotes; lists [1,2], maps {"a":1}.
- Assignment x=1, x+=2, x++, x--, xs[0]=3, m["a"]+=1. Index from 0, negative indices and slices on reads. No field/slice writes.
- Arithmetic + - * / // % **; comparison == != < > <= >= in; and or not; no chained comparisons. a..b is half-open range. c?yes:no lazy; x!?fallback catches ordinary errors lazily, not null.
- print a,b. for i in 5: loops 0..4; for x in xs: iterates. if/elif/else, while, break, continue, return.
- fn add(a,b)=>a+b
- fn int add(int a,int b=2)=>a+b
  Typed named params/result optional: int,float,num,str,bool,list,map,null,fn,any. num=int/float, bool distinct; shallow checks on call/return, no conversion. Defaults defined once. Block function fn f(x): then indented return x. Arrows x=>x*2, (a,b)=>a+b, ()=>1; (x=>x+1)(2). No keyword arguments. Lexical closures.
- Local files import name as n (same directory, name.evo, top-level, no cycles); n.f(x) or n["sum"](x) if member special. Direct public top-level assignments/functions exported. import math allowed outside data profile.
- Collections: xs.len, xs.sum, xs.stats, xs.freq, xs.asc, xs.desc, xs.unique, xs.flat, xs.zip(ys). Implicit it: xs.map(it*2), xs.filter(it>0), xs.count(it>0), xs.any(it>0), xs.all(it>0), xs.group(it[0]), xs.find(it>0), xs.asc(it[0]), xs.unique(it[0]). xs.sum(it*it if it>0), xs.stats(it if it>0), xs.freq(it if it>0); only these 3 support guard. For callback use xs.map(f(it)). find returns null if no match. Stats gives count,sum,min,max,mean; empty min/max/mean null. Ordered sets a|b,a&b,a\b,a^b.
- Numeric arrays: a@b dot/matrix product; a.*b elementwise or scalar multiplication; a.T transpose; a.shape dimensions. Rectangular finite numeric data; matching dimensions.
- fold(xs,0,(a,x)=>a+x), chunks(xs,3), partition(xs,x=>x>0) -> [yes,no], clamp(x,0,10). Lists/map methods append,get,etc. len,sum,min,max,abs,round,range,sorted,int,float,str,bool.
- JSON json.parse(s), json.stringify(x), json.read(path), json.write(path,x). CSV csv.parse(s), csv.stringify(rows), csv.read(path), csv.write(path,rows); cells strings; optional column order/separator. read_text(path), write_text(path,s). Regex s~pattern, rx.scan(s,p), rx.replace(s,p,literal).
- try: indented body; catch e: indented body (e is error text); finally: optional body. raise "error". assert condition[,message]; throws expr; test name: indented asserts. test blocks run only with test command.
- python evo.py check file.evo; lint file.evo [--hints|--json]; run file.evo; test file.evo; compile file.evo -o standalone.py. fix file.evo previews narrow module-name typo corrections, --apply writes after review. Lint is partial, not proof.
- python evo.py audit file.evo; run file.evo --profile data; test file.evo --profile data. Restricted data profile: no imports or file/host/reflection names, only approved builtins and methods; JSON/CSV in memory only. NOT a sandbox; no time/memory limits. Use external isolation for untrusted code.
- python evo.py spec: JSON lexer/precedence/type/policy metadata; grammar.ebnf approximates syntax; compiler is authority. Test outputs and record source, context, feedback and actual model usage separately.
- validate - --profile data reads stdin; JSON ok/errors, each [line,code,message], checks parser/policy without execution or dependency resolution. --plain minimizes feedback. limit file.evo [--test] runs the Linux data profile with wall/CPU/address-space/output caps; trusted code only. Not a sandbox.
