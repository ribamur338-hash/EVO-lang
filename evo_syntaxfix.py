"""Preview bounded missing block-colon repairs; refuse guesses or unresolved syntax.

Never executes source or resolves imports. Only a unique minimum set of insertions in recognizable headers with
existing indented suites may pass the full gate.
"""
from pathlib import Path
from itertools import combinations
import json
import evo
from evo_validate import validate
from evo_repair import diff,apply

MAX_SOURCE=128*1024
HEADERS={"if","elif","else","while","for","fn","try","catch","finally","test"}

def plan(source,*,data=False,max_edits=1,max_checks=512):
    if type(max_edits) is not int or not 1<=max_edits<=3:raise ValueError("max_edits must be in [1,3]")
    if type(max_checks) is not int or not 1<=max_checks<=512:raise ValueError("max_checks must be in [1,512]")
    if len(source.encode("utf-8"))>MAX_SOURCE:raise ValueError("Source exceeds 128 KiB")
    initial=validate(source,data=data)
    result={"source":source,"accepted":None,"edits":[],"initial":initial,"remaining":initial,"checks":0,"budget_exhausted":False}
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
        candidates.append((i,at))
        if len(candidates)>64:return result
    # Search in increasing edit count. A result is accepted only after all
    # combinations at the first successful count have been checked.
    for size in range(1,min(max_edits,len(candidates))+1):
        valid=[]
        for positions in combinations(candidates,size):
            if result["checks"]>=max_checks:
                result["budget_exhausted"]=True
                return result
            result["checks"]+=1
            updated=lines[:]
            for i,at in positions:updated[i]=lines[i][:at]+":"+lines[i][at:]
            candidate="".join(updated)
            after=validate(candidate,data=data)
            if after["ok"]:valid.append((positions,candidate,after))
            if len(valid)>1:return result
        if len(valid)==1:
            positions,candidate,after=valid[0]
            edits=[{"line":i+1,"column":at+1,"insert":":"} for i,at in positions]
            result.update(source=candidate,accepted=edits[0] if size==1 else {"edits":edits},
                          edits=edits,remaining=after)
            return result
    return result

def cli(path,write=False,as_json=False,data=False,max_edits=1):
    path=Path(path)
    with path.open("rb") as f:raw=f.read(MAX_SOURCE+4)
    if len(raw)>MAX_SOURCE+3:raise ValueError("Source exceeds 128 KiB")
    source=raw.decode("utf-8-sig")
    result=plan(source,data=data,max_edits=max_edits)
    if write and result["accepted"]:apply(path,raw,result["source"])
    if as_json:
        print(json.dumps({**result,"applied":bool(write and result["accepted"])},ensure_ascii=False,separators=(",",":")))
    elif result["accepted"]:
        print(diff(source,result["source"],path))
        print("Applied." if write else "Preview only; use --apply to write.")
    elif result["initial"]["ok"]:print("Already valid.")
    else:print("No unique validated colon repair.")
    return int(not result["remaining"]["ok"])
