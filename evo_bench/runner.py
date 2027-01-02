"""Public development benchmark. Local execution is for trusted code ONLY."""
import argparse
import hashlib
import json
import random
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SUITE=Path(__file__).resolve().parent
LANGS={"evo":".evo","python":".py","javascript":".js"}
MAX_SOURCE=128*1024

def load_suite(path=SUITE):
    path=Path(path)
    manifest=json.loads((path/"manifest.json").read_text())
    data={}
    for name in ("tasks.json","cases.json","references.json"):
        raw=(path/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=manifest["sha256"][name]:raise ValueError(f"Corpus hash mismatch: {name}")
        data[name]=json.loads(raw)
    tasks={t["id"]:t for t in data["tasks.json"]}
    cases=data["cases.json"];refs=data["references.json"]
    if len(tasks)!=len(data["tasks.json"]) or set(tasks)!=set(cases) or set(tasks)!=set(refs):raise ValueError("Corpus task IDs inconsistent")
    if len(tasks)!=manifest["tasks"] or sum(len(c) for c in cases.values())!=manifest["cases"]:raise ValueError("Corpus counts inconsistent")
    return manifest,tasks,cases,refs

def equal_json(a,b):
    # JSON has one number type. 3 and 3.0 compare equal, but true and 1 do not.
    if type(a) in (int,float) and type(b) in (int,float):return a==b
    if type(a) is not type(b):return False
    if isinstance(a,list):return len(a)==len(b) and all(equal_json(x,y) for x,y in zip(a,b))
    if isinstance(a,dict):return a.keys()==b.keys() and all(equal_json(a[k],b[k]) for k in a)
    return a==b

def expected_names(task,language):
    ext=LANGS[language]
    return {"main"+ext,"helper"+ext} if task["mode"]=="project" else {"main"+ext}

def check_files(task,language,files):
    if set(files)!=expected_names(task,language):raise ValueError("Incorrect file set for task")
    if any(type(s) is not str for s in files.values()):raise ValueError("Source must be text")
    if sum(len(s.encode("utf-8")) for s in files.values())>MAX_SOURCE:raise ValueError("Source exceeds 128 KiB")

def read_candidate(path,task,language):
    path=Path(path)
    files={}
    for name in expected_names(task,language):
        p=path/name
        if p.is_symlink() or not p.is_file():raise ValueError(f"Expected regular file {name}")
        with p.open("rb") as f:raw=f.read(MAX_SOURCE+1)
        if len(raw)>MAX_SOURCE:raise ValueError("Source exceeds 128 KiB")
        files[name]=raw.decode("utf-8-sig")
    check_files(task,language,files)
    return files

def render_prompt(task,language,*,guide=False):
    ext=LANGS[language]
    if task["mode"]=="repair" and language not in task["starter"]:raise ValueError("No starter for this language")
    names=sorted(expected_names(task,language))
    prompt=f"Language: {language}. Implement solve(x) in main{ext}. Input and return values are JSON-compatible. Do not print or perform file I/O except required module imports. Return only a JSON object mapping these filenames to source strings: {', '.join(names)}. No Markdown fences.\nTask: {task['prompt']}"
    if task["mode"]=="project" and language=="javascript":prompt+=" Use CommonJS require/module.exports for helper.work."
    if task["mode"]=="repair":prompt+="\nRepair this starter:\n"+json.dumps(task["starter"][language],ensure_ascii=False)
    if guide and language=="evo":
        from evo_bench.context import guide as load_guide
        prompt+="\nLanguage reference:\n"+load_guide("quick" if guide is True else guide,task["category"],task=task)
    return prompt+"\n"

def command(language,name):
    if language=="evo":return [sys.executable,str(ROOT/"evo.py"),"run",name]
    if language=="python":return [sys.executable,"-B",name]
    node=shutil.which("node")
    if not node:raise ValueError("Node.js is not installed")
    return [node,name]

def tail(language,x):
    literal=json.dumps(x,ensure_ascii=True,allow_nan=False,separators=(",",":"))
    if language=="evo":
        # JSON Unicode escape pairs would be separate surrogate characters in
        # Python string literals. Direct UTF-8 is lossless for this corpus.
        # Parse a JSON string instead of treating JSON as EVO code.
        encoded=json.dumps(literal,ensure_ascii=True)
        return "\nprint json.stringify(solve(json.parse("+encoded+")))\n"
    if language=="python":return "\nimport json as _bench_json\nprint(_bench_json.dumps(solve(_bench_json.loads("+repr(literal)+")),allow_nan=False))\n"
    return "\nconsole.log(JSON.stringify(solve(JSON.parse("+json.dumps(literal)+"))));\n"

def reject_constant(value):raise ValueError("Nonfinite JSON value: "+value)

def evaluate(task,cases,language,files,*,trusted_local=False,token_counts=False):
    if not trusted_local:raise ValueError("Local execution is not isolated; only explicitly trusted source allowed")
    check_files(task,language,files)
    result=[]
    for case in cases:
        with tempfile.TemporaryDirectory(prefix="evo-bench-") as tmp:
            directory=Path(tmp);name="main"+LANGS[language]
            for filename,source in files.items():
                (directory/filename).write_text(source+(tail(language,case["input"]) if filename==name else ""),encoding="utf-8")
            start=time.perf_counter()
            try:
                p=subprocess.run(command(language,name),cwd=directory,capture_output=True,text=True,timeout=5)
                try:
                    actual=json.loads(p.stdout,parse_constant=reject_constant)
                    correct=p.returncode==0 and equal_json(actual,case["expected"])
                    error=None if correct else "wrong_output" if p.returncode==0 else "runtime_error"
                except (ValueError,TypeError):
                    actual=None;correct=False;error="invalid_json" if p.returncode==0 else "runtime_error"
                row=dict(correct=correct,actual=actual,exit_code=p.returncode,error=error,diagnostic=p.stderr[:500])
            except subprocess.TimeoutExpired:row=dict(correct=False,actual=None,exit_code=None,error="timeout",diagnostic="timeout")
            row.update(input=case["input"],expected=case["expected"],elapsed_seconds=time.perf_counter()-start)
            result.append(row)
    tokens=None
    if token_counts:
        import tiktoken
        tokens={n:sum(len(tiktoken.get_encoding(n).encode_ordinary(src)) for src in files.values()) for n in ("o200k_base","cl100k_base")}
    return dict(task=task["id"],category=task["category"],mode=task["mode"],language=language,
                source_sha256={k:hashlib.sha256(v.encode()).hexdigest() for k,v in sorted(files.items())},
                source_tokens=tokens,passed=sum(r["correct"] for r in result),total=len(result),cases=result)

def verify(manifest,tasks,cases,refs,*,languages=("evo","python"),task_id=None,token_counts=False):
    rows=[]
    for id,task in tasks.items():
        if task_id and id!=task_id:continue
        for language in languages:
            if language not in refs[id]:raise ValueError(f"No {language} reference for {id}")
            row=evaluate(task,cases[id],language,refs[id][language],trusted_local=True,token_counts=token_counts)
            rows.append(row)
            if row["passed"]!=row["total"]:
                print(f"FAIL {id} {language}: {row['cases']}",file=sys.stderr)
    totals={l:{"tasks":sum(r["language"]==l for r in rows),
               "tasks_passed":sum(r["language"]==l and r["passed"]==r["total"] for r in rows),
               "cases":sum(r["total"] for r in rows if r["language"]==l),
               "cases_passed":sum(r["passed"] for r in rows if r["language"]==l)} for l in languages}
    if token_counts:
        for l in languages:totals[l]["source_tokens"]={n:sum(r["source_tokens"][n] for r in rows if r["language"]==l) for n in ("o200k_base","cl100k_base")}
    return dict(corpus=manifest,kind="trusted_author_reference_verification",independent=False,model_usage=None,totals=totals,results=rows)

def verify_starters(manifest,tasks,cases):
    rows=[]
    for id,task in tasks.items():
        if task["mode"]!="repair":continue
        for language,files in task["starter"].items():
            row=evaluate(task,cases[id],language,files,trusted_local=True)
            rows.append(row)
    caught=sum(r["passed"]<r["total"] for r in rows)
    return dict(corpus=manifest["version"],kind="known_broken_starter_controls",
                caught=caught,total=len(rows),results=rows)

def schedule(tasks,languages,repeats,seed):
    if not 1<=repeats<=20:raise ValueError("repeats must be 1..20")
    rows=[dict(task=t,language=l,repeat=i) for t in tasks for l in languages for i in range(repeats)]
    random.Random(seed).shuffle(rows)
    return rows

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("manifest")
    p=sub.add_parser("verify-starters");p.add_argument("--out",type=Path)
    p=sub.add_parser("prompt");p.add_argument("task");p.add_argument("language",choices=LANGS);p.add_argument("--guide",action="store_true");p.add_argument("--guide-style",choices=("quick","compact","adaptive","selective","lean","full"))
    p=sub.add_parser("verify");p.add_argument("--task");p.add_argument("--language",choices=("evo","python"));p.add_argument("--tokens",action="store_true");p.add_argument("--out",type=Path)
    p=sub.add_parser("run");p.add_argument("task");p.add_argument("language",choices=LANGS);p.add_argument("directory",type=Path);p.add_argument("--trusted-local",action="store_true");p.add_argument("--tokens",action="store_true")
    p=sub.add_parser("schedule");p.add_argument("--seed",type=int,default=17);p.add_argument("--repeats",type=int,default=3);p.add_argument("--language",choices=LANGS,action="append")
    ns=parser.parse_args()
    manifest,tasks,cases,refs=load_suite()
    try:
        if ns.command=="manifest":result=manifest
        elif ns.command=="verify-starters":
            result=verify_starters(manifest,tasks,cases)
            if ns.out:
                ns.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
                print(json.dumps({k:result[k] for k in ("caught","total")}))
                return int(result["caught"]!=result["total"])
        elif ns.command=="prompt":
            print(render_prompt(tasks[ns.task],ns.language,guide=ns.guide_style or ns.guide),end="");return 0
        elif ns.command=="schedule":
            languages=ns.language or ["evo","python"]
            if len(set(languages))!=len(languages):raise ValueError("Duplicate language")
            # Repair requires language-specific starters, currently EVO/Python.
            if "javascript" in languages:raise ValueError("Full schedule requires repair starters; JS starter corpus not yet provided")
            result=dict(corpus=manifest["version"],seed=ns.seed,trials=schedule(tasks,languages,ns.repeats,ns.seed))
        elif ns.command=="run":
            if not ns.trusted_local:raise ValueError("Use external isolation for untrusted candidates; --trusted-local only for reviewed source")
            task=tasks[ns.task];result=evaluate(task,cases[ns.task],ns.language,read_candidate(ns.directory,task,ns.language),trusted_local=True,token_counts=ns.tokens)
        else:
            if ns.task and ns.task not in tasks:raise ValueError("Unknown task")
            result=verify(manifest,tasks,cases,refs,languages=(ns.language,) if ns.language else ("evo","python"),task_id=ns.task,token_counts=ns.tokens)
            if ns.out:
                ns.out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
                print(json.dumps(result["totals"],indent=2))
                return int(any(x["cases_passed"]!=x["cases"] for x in result["totals"].values()))
        print(json.dumps(result,ensure_ascii=False,indent=2))
        if ns.command=="run":return int(result["passed"]!=result["total"])
        if ns.command=="verify-starters":return int(result["caught"]!=result["total"])
        if ns.command=="verify":return int(any(x["cases_passed"]!=x["cases"] for x in result["totals"].values()))
        return 0
    except (ValueError,KeyError,OSError) as exc:
        print(f"EVO-Bench: {exc}",file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
