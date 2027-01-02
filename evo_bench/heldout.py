"""Private evaluator-side intake and prompt export; no model or code execution."""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path
from evo_bench.isolated import strict_json
from evo_bench.runner import load_suite,render_prompt,tail
from evo_bench.trials import canonical

MAX_FILE=4*1024*1024
CATEGORIES={"data","math","algorithms","text_json"}
ID=re.compile(r"[a-z][a-z0-9_]{0,63}\Z")

def read(path):
    if path.is_symlink() or not path.is_file():raise ValueError("Expected regular private file")
    with path.open("rb") as f:raw=f.read(MAX_FILE+1)
    if len(raw)>MAX_FILE:raise ValueError("Private file too large")
    return strict_json(raw),hashlib.sha256(raw).hexdigest()

def validate(tasks,cases):
    if type(tasks) is not list or not 1<=len(tasks)<=100 or type(cases) is not dict:
        raise ValueError("Expected 1..100 tasks and matching cases")
    _,public,_,_=load_suite()
    result={}
    for task in tasks:
        if type(task) is not dict or set(task)!={"id","category","mode","prompt"}:
            raise ValueError("Private task must contain only id/category/mode/prompt")
        id=task["id"]
        if type(id) is not str or not ID.fullmatch(id) or id in result or id in public:
            raise ValueError("Private ID invalid, duplicate or public ID reused")
        if type(task["category"]) is not str or task["category"] not in CATEGORIES or task["mode"]!="function":
            raise ValueError("Private pilot currently supports single-file function tasks")
        if type(task["prompt"]) is not str or not task["prompt"].strip() or len(task["prompt"].encode())>8192:
            raise ValueError("Invalid task statement")
        result[id]=task
    if set(result)!=set(cases):raise ValueError("Task/case keys differ")
    for rows in cases.values():
        if type(rows) is not list or not 3<=len(rows)<=30:raise ValueError("Require 3..30 cases per task")
        seen=set()
        for case in rows:
            if type(case) is not dict or set(case)!={"input","expected"}:
                raise ValueError("Case must contain only input/expected")
            key=canonical(case["input"])
            if key in seen:raise ValueError("Duplicate case input")
            seen.add(key)
            if len(canonical(case))>32768 or any(len(tail(lang,case["input"]).encode())>131072 for lang in ("evo","python")):
                raise ValueError("Private case too large")
    return result

def contents(root):
    tasks,th=read(root/"tasks.json");cases,ch=read(root/"cases.json")
    return validate(tasks,cases),cases,{"tasks.json":th,"cases.json":ch}

def freeze(root,reviewer):
    if type(reviewer) is not str or not reviewer.strip() or len(reviewer)>256:raise ValueError("Reviewer declaration required")
    tasks,cases,hashes=contents(root)
    manifest={"kind":"heldout_intake_v1_not_independence_attestation","reviewer":reviewer,
              "tasks":len(tasks),"cases":sum(map(len,cases.values())),"sha256":hashes}
    fd=os.open(root/"manifest.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(manifest,f,indent=2);f.write("\n")
    return manifest

def load(root):
    root=Path(root);manifest,_=read(root/"manifest.json")
    tasks,cases,hashes=contents(root)
    if (type(manifest) is not dict or set(manifest)!={"kind","reviewer","tasks","cases","sha256"}
        or manifest["kind"]!="heldout_intake_v1_not_independence_attestation"
        or type(manifest["reviewer"]) is not str or not manifest["reviewer"].strip() or len(manifest["reviewer"])>256
        or type(manifest["tasks"]) is not int or manifest["tasks"]!=len(tasks)
        or type(manifest["cases"]) is not int or manifest["cases"]!=sum(map(len,cases.values()))
        or manifest["sha256"]!=hashes):
        raise ValueError("Private frozen manifest mismatch")
    return manifest,tasks,cases

def prompt(root,task,language,style="lean"):
    _,tasks,_=load(root)
    if language not in ("evo","python"):raise ValueError("Unsupported language")
    # Only the task statement/contract passes to the generation process.
    return render_prompt(tasks[task],language,guide=style if language=="evo" else False)

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    f=sub.add_parser("freeze");f.add_argument("directory",type=Path);f.add_argument("--reviewer",required=True)
    q=sub.add_parser("prompt");q.add_argument("directory",type=Path);q.add_argument("task");q.add_argument("language",choices=("evo","python"));q.add_argument("--guide",choices=("quick","compact","adaptive","selective","lean","full"),default="lean")
    a=p.parse_args()
    try:
        if a.command=="freeze":
            m=freeze(a.directory,a.reviewer)
            print(json.dumps({"frozen":True,"tasks":m["tasks"],"cases":m["cases"],"independence_verified":False}))
        else:print(prompt(a.directory,a.task,a.language,a.guide),end="")
        return 0
    except (ValueError,KeyError,OSError,TypeError,RecursionError,UnicodeError):
        # Do not echo private task/case data in diagnostics.
        print("EVO heldout: invalid or unavailable frozen input",file=sys.stderr);return 2

if __name__=="__main__":raise SystemExit(main())
