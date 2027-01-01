"""Preview one missing block colon; refuse guesses or unresolved syntax.

Never executes source or resolves imports. Only a unique insertion in a
recognizable header with an existing indented suite may pass the full gate.
"""
from pathlib import Path
import json
import evo
from evo_validate import validate
from evo_repair import diff,apply

MAX_SOURCE=128*1024
HEADERS={"if","elif","else","while","for","fn","try","catch","finally","test"}

def plan(source,*,data=False):
    if len(source.encode("utf-8"))>MAX_SOURCE:raise ValueError("Source exceeds 128 KiB")
    initial=validate(source,data=data)
    result={"source":source,"accepted":None,"initial":initial,"remaining":initial}
    if initial["ok"]:return result
    if initial["errors"][0][1]!="S101":return result
    lines=source.splitlines(keepends=True)
    records=[]
    try:
        for i,line in enumerate(lines):
            ts=evo.lex(line,i+1)
            if not ts:continue
            prefix=line[:len(line)-len(line.lstrip())]
            if "\t" in prefix:return result
            records.append((i,len(prefix),ts))
    except evo.EvoSyntax:return result
    candidates=[]
    for (i,indent,ts),(j,next_indent,_) in zip(records,records[1:]):
        if next_indent<=indent or ts[0] not in HEADERS or ts[-1]==":":continue
        if ts[0]=="fn" and ts[-1]!=")":continue
        # The complete parser decides if the remaining header tokens are valid.
        code_tokens=[]
        for m in evo.TOKEN.finditer(lines[i]):
            if m.group().startswith("#"):break
            if not m.group().isspace():code_tokens.append(m)
        if not code_tokens:continue
        at=code_tokens[-1].end()
        updated=lines[:]
        updated[i]=lines[i][:at]+":"+lines[i][at:]
        candidate="".join(updated)
        candidates.append((i+1,at+1,candidate))
        if len(candidates)>64:return result
    valid=[]
    for line,column,candidate in candidates:
        after=validate(candidate,data=data)
        if after["ok"]:valid.append((line,column,candidate,after))
        if len(valid)>1:return result
    if len(valid)==1:
        line,column,candidate,after=valid[0]
        result.update(source=candidate,accepted={"line":line,"column":column,"insert":":"},remaining=after)
    return result

def cli(path,write=False,as_json=False,data=False):
    path=Path(path)
    with path.open("rb") as f:raw=f.read(MAX_SOURCE+4)
    if len(raw)>MAX_SOURCE+3:raise ValueError("Source exceeds 128 KiB")
    source=raw.decode("utf-8-sig")
    result=plan(source,data=data)
    if write and result["accepted"]:apply(path,raw,result["source"])
    if as_json:
        print(json.dumps({**result,"applied":bool(write and result["accepted"])},ensure_ascii=False,separators=(",",":")))
    elif result["accepted"]:
        print(diff(source,result["source"],path))
        print("Applied." if write else "Preview only; use --apply to write.")
    elif result["initial"]["ok"]:print("Already valid.")
    else:print("No unique validated colon insertion.")
    return int(not result["remaining"]["ok"])
