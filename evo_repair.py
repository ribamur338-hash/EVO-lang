"""Conservative source repairs for explicit, uniquely suggested module typos.

Never executes candidate code. Default is review-only; writing is opt-in.
A clean lint is not a proof of intended behavior.
"""
import difflib
import os
import stat
import tempfile
from pathlib import Path
import evo

def diagnosis_key(d):
    return d["file"],d["line"],d["code"],d["message"]

def replace_member(src,issue):
    """Replace only one exact token triple in the diagnosed source line."""
    edit=issue.get("edit")
    if not edit or not issue.get("line"):return None
    lines=src.splitlines(keepends=True)
    index=issue["line"]-1
    if not 0<=index<len(lines):return None
    line=lines[index]
    tokens=[]
    for match in evo.TOKEN.finditer(line):
        token=match.group()
        if token.startswith("#"):break
        if not token.isspace():tokens.append(match)
    hits=[]
    pattern=[edit["receiver"],".",edit["old"]]
    for i in range(len(tokens)-2):
        if [m.group() for m in tokens[i:i+3]]==pattern:
            hits.append(tokens[i+2])
    if len(hits)!=1:return None
    token=hits[0]
    lines[index]=line[:token.start()]+edit["new"]+line[token.end():]
    return "".join(lines)

def plan(src,filename):
    """Try local repairs one at a time; reject any new static diagnostic."""
    filename=str(filename)
    current=src
    diagnostics=evo.lint_source(current,filename)
    initial=diagnostics
    accepted=[];attempted=set()
    # Finite: each accepted edit strictly reduces the diagnostic set.
    while True:
        candidates=[d for d in diagnostics if d["file"]==filename and d.get("edit")
                    and diagnosis_key(d) not in attempted]
        if not candidates:break
        issue=candidates[0];key=diagnosis_key(issue);attempted.add(key)
        updated=replace_member(current,issue)
        if updated is None:continue
        try:new=evo.lint_source(updated,filename)
        except evo.EvoSyntax:continue
        before={diagnosis_key(d) for d in diagnostics}
        after={diagnosis_key(d) for d in new}
        if key not in after and after<before:
            current=updated;diagnostics=new;accepted.append(issue)
    return dict(source=current,accepted=accepted,remaining=diagnostics,initial=initial)

def diff(src,updated,filename):
    return "\n".join(difflib.unified_diff(src.splitlines(),updated.splitlines(),
                  fromfile=str(filename),tofile=str(filename)+" (proposed)",lineterm=""))

def apply(path,original,updated):
    """Atomically replace exactly the reviewed entry file; preserve BOM/mode."""
    path=Path(path)
    if path.is_symlink():raise evo.EvoSyntax("Refusing to apply repairs to a symbolic link.")
    if path.read_bytes()!=original:raise evo.EvoSyntax("Source changed during repair; retry.")
    bom=b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b""
    mode=stat.S_IMODE(path.stat().st_mode)
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,prefix=".evo-fix-",delete=False) as f:
            tmp=Path(f.name)
            f.write(bom+updated.encode("utf-8"))
        tmp.chmod(mode)
        if path.is_symlink() or path.read_bytes()!=original:raise evo.EvoSyntax("Source changed during repair; retry.")
        os.replace(tmp,path)
    finally:
        if tmp is not None and tmp.exists():tmp.unlink()

def cli(path,write=False):
    original=Path(path).read_bytes()
    src=original.decode("utf-8-sig")
    result=plan(src,path)
    if result["accepted"]:
        print(diff(src,result["source"],path))
        if write:
            apply(path,original,result["source"])
            print(f"Applied {len(result['accepted'])} reviewed candidate repair(s).")
        else:print(f"Preview: {len(result['accepted'])} candidate repair(s); use --apply to write.")
    else:print("No automatic repair candidates accepted.")
    for d in result["remaining"]:
        print(f"{d['file']}:{d['line']} {d['code']}: {d['message']} | {d['hint']}")
    return int(bool(result["remaining"]))
