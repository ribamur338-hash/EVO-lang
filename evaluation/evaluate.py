"""Offline evaluation of TRUSTED single-file candidate solutions."""
import argparse
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TASKS=json.loads(Path(__file__).with_name("tasks.json").read_text())

def evaluate(task,language,source,usage=None,*,preflight=False,profile=None,guide=None,bounded=False):
    """Run each case in a fresh process. This is NOT a security sandbox."""
    import tiktoken
    src=Path(source).read_text(encoding="utf-8")
    enc={n:tiktoken.get_encoding(n) for n in ("o200k_base","cl100k_base")}
    def counts(text):return {n:len(e.encode(text)) for n,e in enc.items()}
    tokens=counts(src)
    if language!="evo" and (profile or guide):raise ValueError("EVO profile/guide options require EVO")
    if bounded and (language!="evo" or profile!="data"):raise ValueError("bounded evaluation requires EVO --profile data")
    context=None
    if guide:
        guide_path=ROOT/("AI_QUICK.md" if guide=="quick" else "AI_GUIDE.md")
        context=dict(guide=guide,reference_tokens=counts(guide_path.read_text(encoding="utf-8")))
    lint=None
    if preflight:
        if language!="evo":raise ValueError("lint preflight is available for EVO only")
        with tempfile.TemporaryDirectory() as d:
            Path(d,"candidate.evo").write_text(src,encoding="utf-8")
            start=time.perf_counter()
            try:
                p=subprocess.run([sys.executable,str(ROOT/"evo.py"),"lint","candidate.evo"],cwd=d,capture_output=True,text=True,timeout=5)
                feedback=p.stdout+p.stderr
                lint=dict(exit_code=p.returncode,feedback=feedback,feedback_tokens=counts(feedback))
            except subprocess.TimeoutExpired:
                lint=dict(exit_code=None,feedback="timeout",feedback_tokens=counts("timeout"))
            lint["elapsed_seconds"]=time.perf_counter()-start
    if usage is not None:
        required={"generation_input_tokens","generation_output_tokens","repair_input_tokens","repair_output_tokens","repair_attempts"}
        if set(usage)!=required or any(type(v)is not int or v<0 for v in usage.values()):
            raise ValueError("usage must contain exactly the five nonnegative integer counters documented in README")
    results=[]
    for value,expected in TASKS[task]["cases"]:
        with tempfile.TemporaryDirectory() as d:
            literal=json.dumps(value,ensure_ascii=False)
            if language=="evo":
                tail=f"\nprint json.stringify(solve({literal}))\n"
                name="candidate.evo";cmd=[sys.executable,str(ROOT/"evo.py"),"run",name]
                if bounded:cmd=[sys.executable,str(ROOT/"evo.py"),"limit",name]
                elif profile:cmd+=["--profile",profile]
            else:
                tail=f"\nimport json as _eval_json\nprint(_eval_json.dumps(solve({value!r})))\n"
                name="candidate.py";cmd=[sys.executable,name]
            Path(d,name).write_text(src+"\n"+tail,encoding="utf-8")
            start=time.perf_counter()
            try:
                p=subprocess.run(cmd,cwd=d,capture_output=True,text=True,timeout=5)
                try:
                    actual=json.loads(p.stdout)
                    # Strict JSON type comparison, independent of object key order.
                    ok=p.returncode==0 and json.dumps(actual,sort_keys=True)==json.dumps(expected,sort_keys=True)
                except (ValueError,TypeError):actual=None;ok=False
                result=dict(correct=ok,actual=actual,exit_code=p.returncode,diagnostic=p.stderr[:500])
            except subprocess.TimeoutExpired:result=dict(correct=False,diagnostic="timeout")
            result.update(input=value,expected=expected,elapsed_seconds=time.perf_counter()-start)
            results.append(result)
    return dict(task=task,language=language,source_tokens=tokens,model_usage=usage,lint_preflight=lint,profile=profile,bounded=bounded,reference_context=context,
                passed=sum(r["correct"] for r in results),total=len(results),cases=results)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task",choices=TASKS)
    parser.add_argument("language",choices=("evo","python"))
    parser.add_argument("source",type=Path)
    parser.add_argument("--usage",type=Path)
    parser.add_argument("--lint",action="store_true",help="record EVO preflight feedback separately")
    parser.add_argument("--profile",choices=("data",))
    parser.add_argument("--bounded",action="store_true",help="Linux resource limits; requires --profile data")
    parser.add_argument("--guide",choices=("quick","full"))
    args=parser.parse_args()
    usage=json.loads(args.usage.read_text()) if args.usage else None
    report=evaluate(args.task,args.language,args.source,usage,preflight=args.lint,profile=args.profile,guide=args.guide,bounded=args.bounded)
    print(json.dumps(report,indent=2,ensure_ascii=False))
    return int(report["passed"]!=report["total"])
if __name__=="__main__":sys.exit(main())
