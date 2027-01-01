"""Conservative source-token optimizer: parser, identical generated AST and maps.

The optimizer never executes inputs or resolves imports. It is a bounded local
search, not a proof of semantic equivalence for arbitrary source introspection.
"""
import ast
import json
import sys
import warnings
from pathlib import Path
import evo

ENCODINGS=("o200k_base","cl100k_base")
MAX_SOURCE=128*1024
MAX_SEEN_BYTES=2*1024*1024

def fingerprint(src,*,_lex_cache=None):
    compiler=evo.Compiler(src,_lex_cache=_lex_cache)
    code=compiler.compile()
    return (ast.dump(ast.parse(code),include_attributes=False),
            tuple(compiler.source_lines),tuple(compiler.imports),
            tuple(sorted(compiler.exports)),tuple(compiler.tests))

def token_counter():
    try:import tiktoken
    except ImportError as exc:raise ValueError("optimize requires tiktoken (python -m pip install tiktoken)") from exc
    enc={name:tiktoken.get_encoding(name) for name in ENCODINGS}
    return lambda src:{name:len(e.encode_ordinary(src)) for name,e in enc.items()}

def tokens(line):
    out=[]
    for m in evo.TOKEN.finditer(line):
        if m.group().startswith("#"):break
        if not m.group().isspace():out.append(m)
    return out

def compact_line(line):
    """Preserve indentation, comment text and line ending."""
    ts=tokens(line)
    if not ts:return line
    parts=[line[:ts[0].start()],ts[0].group()]
    for a,b in zip(ts,ts[1:]):
        left,right=a.group(),b.group()
        gap=line[a.end():b.start()]
        if gap:
            try:sep="" if evo.lex(left+right,1)==[left,right] else " "
            except evo.EvoSyntax:sep=gap
            gap=sep
        parts.extend((gap,right))
    parts.append(line[ts[-1].end():])
    return "".join(parts)

def line_candidates(line):
    ts=tokens(line)
    vs=[m.group() for m in ts]
    def splice(i,j,replacement):
        return line[:ts[i].start()]+replacement+line[ts[j].end():]
    def simple(x):
        return bool(evo.NAME.fullmatch(x) or x.isdigit())
    compact=compact_line(line)
    if compact!=line:yield "spacing",compact
    # Alternative individual whitespace changes can win where global compaction
    # changes lexing or loses the tokenizer tradeoff.
    for a,b in zip(ts,ts[1:]):
        if b.start()>a.end():
            yield "spacing",line[:a.end()]+line[b.start():]
    # A compact declaration is eligible only if it compiles identically.
    if len(vs)>=5 and vs[0]=="fn" and vs[2]=="(":
        end=evo.closing_paren(vs,2,1)
        if end+1<len(vs) and vs[end+1]=="=>":
            yield "function",line[:ts[0].start()]+line[ts[1].start():ts[end+1].start()]+"="+line[ts[end+1].end():]
    elif len(vs)>=4 and evo.NAME.fullmatch(vs[0]) and vs[1]=="(":
        end=evo.closing_paren(vs,1,1)
        if end+1<len(vs) and vs[end+1]=="=":
            yield "function",line[:ts[0].start()]+"fn "+line[ts[0].start():ts[end+1].start()]+"=>"+line[ts[end+1].end():]
    stack=[]
    for i,v in enumerate(vs):
        if v=="(":
            stack.append(i)
        elif v==")" and stack:
            j=stack.pop()
            yield "parentheses",line[:ts[j].start()]+line[ts[j].end():ts[i].start()]+line[ts[i].end():]
        if v=="not":yield "negation",splice(i,i,"!")
        elif v=="!":yield "negation",splice(i,i,"not ")
        elif v in ("+=","-=") and vs[i+1:]==["1"]:
            yield "increment",splice(i,i+1,"++" if v=="+=" else "--")
        elif v in ("++","--"):
            yield "increment",splice(i,i,"+=1" if v=="++" else "-=1")
        if v.startswith(('"',"'")):
            value=ast.literal_eval(v)
            for quoted in (repr(value),json.dumps(value,ensure_ascii=False)):
                if quoted!=v:yield "quotes",splice(i,i,quoted)
        if i+3<len(vs) and v in ("sum","len") and vs[i+1]=="(" and simple(vs[i+2]) and vs[i+3]==")":
            yield "collection",splice(i,i+3,vs[i+2]+"."+v)
        if i+2<len(vs) and simple(v) and vs[i+1]=="." and vs[i+2] in ("sum","len"):
            yield "collection",splice(i,i+2,vs[i+2]+"("+v+")")
        if i+5<len(vs) and v=="range" and vs[i+1]=="(" and simple(vs[i+2]) and vs[i+3]=="," and simple(vs[i+4]) and vs[i+5]==")":
            yield "range",splice(i,i+5,vs[i+2]+".."+vs[i+4])
        if i+2<len(vs) and simple(v) and vs[i+1]==".." and simple(vs[i+2]):
            yield "range",splice(i,i+2,"range("+v+","+vs[i+2]+")")

def optimize(source,*,max_checks=512,counter=None):
    if len(source.encode("utf-8"))>MAX_SOURCE:raise ValueError("Source exceeds 128 KiB optimizer cap")
    if type(max_checks) is not int or not 1<=max_checks<=4096:raise ValueError("max_checks must be in [1,4096]")
    lex_cache={}
    original=fingerprint(source,_lex_cache=lex_cache)
    # Caller-provided scorers are not necessarily deterministic. Memoize
    # candidates only when the built-in tokenizer is selected.
    use_seen=counter is None
    counter=counter or token_counter()
    before=counter(source)
    current=source;score=before;changes=[];checks=0
    seen=set();seen_bytes=0
    def consider(rule,candidate,line):
        nonlocal current,score,checks,seen_bytes
        if checks>=max_checks or candidate==current:return False
        checks+=1
        # Keep the original attempt budget and search order. A deterministic
        # score that failed strict descent cannot improve at a later score.
        if use_seen:
            if candidate in seen:return False
            size=sys.getsizeof(candidate)
            if seen_bytes+size<=MAX_SEEN_BYTES:
                seen.add(candidate);seen_bytes+=size
        new=counter(candidate)
        if not all(new[k]<=score[k] for k in ENCODINGS) or not any(new[k]<score[k] for k in ENCODINGS):return False
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore",SyntaxWarning)
                if fingerprint(candidate,_lex_cache=lex_cache)!=original:return False
        except (evo.EvoSyntax,RecursionError,SyntaxError,ValueError):return False
        changes.append(dict(rule=rule,line=line,tokens_saved={k:score[k]-new[k] for k in ENCODINGS}))
        current,score=candidate,new
        return True
    consider("spacing_all","".join(compact_line(x) for x in current.splitlines(keepends=True)),None)
    # First-improvement local search; work on each line and restart only after
    # an accepted edit. Strict token descent gives a finite search.
    while checks<max_checks:
        changed=False
        lines=current.splitlines(keepends=True)
        for i in range(len(lines)):
            while checks<max_checks:
                line=lines[i]
                accepted=False
                for rule,proposal in line_candidates(line):
                    if checks>=max_checks:break
                    new="".join(lines[:i]+[proposal]+lines[i+1:])
                    if consider(rule,new,i+1):
                        changed=accepted=True
                        lines=current.splitlines(keepends=True)
                        break
                if not accepted:break
            if checks>=max_checks:break
        if not changed:break
    return dict(source=current,before=before,after=score,checks=checks,
                budget_exhausted=checks>=max_checks,changes=changes)

def cli(path,write=False,as_json=False,max_checks=512):
    from evo_repair import apply,diff
    path=Path(path)
    with path.open("rb") as f:raw=f.read(MAX_SOURCE+4)
    if len(raw)>MAX_SOURCE+3:raise ValueError("Source exceeds 128 KiB optimizer cap")
    source=raw.decode("utf-8-sig")
    result=optimize(source,max_checks=max_checks)
    changed=result["source"]!=source
    if write and changed:apply(path,raw,result["source"])
    if as_json:
        print(json.dumps({**result,"applied":bool(write and changed)},ensure_ascii=False,separators=(",",":")))
    else:
        if changed:print(diff(source,result["source"],path))
        for name in ENCODINGS:print(f"{name}: {result['before'][name]} -> {result['after'][name]} tokens")
        print(f"{result['checks']} candidates checked; "+("applied." if write and changed else "preview only." if changed else "no improvement found."))
        if result["budget_exhausted"]:print("Search budget exhausted; no global minimum claimed.")
    return 0
