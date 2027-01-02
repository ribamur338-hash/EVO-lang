"""Offline, nonexecuting trial ledger. No model calls, no source execution."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from evo_bench.runner import load_suite,render_prompt,schedule

MAX_FILE=32*1024*1024
VERDICTS={"pass","fail","error","timeout"}
USAGE_FIELDS={"input_tokens","output_tokens","cached_input_tokens","cost_microusd"}

def canonical(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")
def digest(value):return hashlib.sha256(canonical(value)).hexdigest()

def make_plan(manifest,tasks,*,provider,model,languages=("evo","python"),repeats=3,seed=17,max_attempts=3,
              max_output_tokens=4096,settings=None,kind="synthetic",task_ids=None,guide_style="quick",repair_style="legacy"):
    if not isinstance(provider,str) or not provider.strip() or not isinstance(model,str) or not model.strip():raise ValueError("provider and model must be nonempty")
    if len(set(languages))!=len(languages) or not languages or set(languages)-{"evo","python"}:raise ValueError("Full trial ledger supports EVO and Python")
    if type(max_attempts) is not int or not 1<=max_attempts<=10:raise ValueError("max_attempts must be 1..10")
    if type(max_output_tokens) is not int or not 1<=max_output_tokens<=1000000:raise ValueError("max_output_tokens must be 1..1000000")
    if kind not in ("synthetic","model"):raise ValueError("kind must be synthetic or model")
    if settings is not None and type(settings) is not dict:raise ValueError("settings must be an object")
    if task_ids is None:task_ids=list(tasks)
    if not task_ids or len(set(task_ids))!=len(task_ids) or set(task_ids)-set(tasks):raise ValueError("Invalid task selection")
    from evo_bench.context import STYLES
    if guide_style not in STYLES:raise ValueError("Unknown guide style")
    from evo_bench.repair_context import STYLES as REPAIR_STYLES
    if repair_style not in REPAIR_STYLES:raise ValueError("Unknown repair style")
    prompts={};repair_prompts={};retry_contexts={}
    for id in task_ids:
        for language in languages:
            text=render_prompt(tasks[id],language,guide=guide_style if language=="evo" else False)
            prompts[id+"/"+language]={"text":text,"sha256":hashlib.sha256(text.encode("utf-8")).hexdigest()}
            if repair_style=="focused":
                alternate=render_prompt(tasks[id],language,guide="adaptive" if language=="evo" else False)
                repair_prompts[id+"/"+language]={"text":alternate,"sha256":hashlib.sha256(alternate.encode("utf-8")).hexdigest()}
            elif repair_style in ("escalating","lean-escalating"):
                from evo_bench.repair_context import freeze_escalating
                retry_contexts[id+"/"+language]=freeze_escalating(tasks[id],language,compact_cards=repair_style=="lean-escalating")
    trials=[]
    for i,row in enumerate(schedule(task_ids,languages,repeats,seed),1):
        key=row["task"]+"/"+row["language"]
        trials.append({"id":f"T{i:04d}",**row,"prompt_key":key,"prompt_sha256":prompts[key]["sha256"]})
    plan={"schema":1,"kind":kind,"corpus":manifest["version"],"corpus_sha256":manifest["sha256"],
          "provider":provider,"model":model,"settings":settings or {},"seed":seed,"repeats":repeats,
          "max_attempts":max_attempts,"max_output_tokens":max_output_tokens,"guide_style":guide_style,"repair_style":repair_style,"prompts":prompts,"trials":trials}
    if repair_style=="focused":plan["repair_prompts"]=repair_prompts
    if repair_style in ("escalating","lean-escalating"):plan["retry_contexts"]=retry_contexts
    return {**plan,"plan_id":digest(plan)}

def validate_plan(plan):
    if type(plan) is not dict or plan.get("schema")!=1:raise ValueError("Invalid plan schema")
    body={k:v for k,v in plan.items() if k!="plan_id"}
    if plan.get("plan_id")!=digest(body):raise ValueError("Plan hash mismatch")
    if plan.get("kind") not in ("synthetic","model"):raise ValueError("Invalid plan kind")
    if type(plan.get("max_attempts")) is not int or not 1<=plan["max_attempts"]<=10:raise ValueError("Invalid max_attempts")
    if type(plan.get("max_output_tokens")) is not int or not 1<=plan["max_output_tokens"]<=1000000:raise ValueError("Invalid max_output_tokens")
    trials=plan["trials"];prompts=plan["prompts"]
    style=plan.get("repair_style","legacy")
    if style not in ("legacy","compact","focused","escalating","lean-escalating"):raise ValueError("Unknown repair style")
    if style=="focused":
        alternate=plan["repair_prompts"]
        if alternate.keys()!=prompts.keys():raise ValueError("Repair prompt keys differ")
        for p in alternate.values():
            if hashlib.sha256(p["text"].encode("utf-8")).hexdigest()!=p["sha256"]:raise ValueError("Repair prompt hash mismatch")
    elif "repair_prompts" in plan:raise ValueError("Unexpected repair prompts")
    if style in ("escalating","lean-escalating"):
        contexts=plan["retry_contexts"]
        if type(contexts) is not dict or contexts.keys()!=prompts.keys():raise ValueError("Retry context keys differ")
        for key,ctx in contexts.items():
            if type(ctx) is not dict or set(ctx)!={"lean","broad","starter_sha256"}:raise ValueError("Invalid retry context")
            for variant in ("lean","broad"):
                p=ctx[variant]
                if (type(p) is not dict or set(p)!={"text","sha256"} or type(p["text"]) is not str
                    or hashlib.sha256(p["text"].encode("utf-8")).hexdigest()!=p["sha256"]):
                    raise ValueError("Retry context hash mismatch")
            h=ctx["starter_sha256"]
            if h is not None and (type(h) is not str or len(h)!=64 or any(c not in "0123456789abcdef" for c in h)):
                raise ValueError("Invalid starter hash")
            if h is not None:
                from evo_bench.repair_context import starter_from_text
                if any(digest(starter_from_text(ctx[v]["text"]))!=h for v in ("lean","broad")):
                    raise ValueError("Frozen starter hash mismatch")
            if key.endswith("/python") and (h is not None or ctx["lean"]!=prompts[key] or ctx["broad"]!=prompts[key]):
                raise ValueError("Python retry control mismatch")
    elif "retry_contexts" in plan:raise ValueError("Unexpected retry contexts")

    if not trials or len(trials)>4000:raise ValueError("Invalid trial count")
    ids=set();keys=set()
    for trial in trials:
        id=trial["id"];key=(trial["task"],trial["language"],trial["repeat"])
        if id in ids or key in keys:raise ValueError("Duplicate scheduled trial")
        ids.add(id);keys.add(key)
        if trial["prompt_key"]!=trial["task"]+"/"+trial["language"]:raise ValueError("Prompt key mismatch")
        prompt=prompts[trial["prompt_key"]]
        h=hashlib.sha256(prompt["text"].encode("utf-8")).hexdigest()
        if h!=prompt["sha256"] or h!=trial["prompt_sha256"]:raise ValueError("Prompt hash mismatch")
    return {t["id"]:t for t in trials}

def nonnegative(value):
    return value is None or (type(value) is int and value>=0)

def summarize(plan,records):
    """Validate externally supplied records; distinguish missing usage from zero."""
    trials=validate_plan(plan)
    by_id={id:[] for id in trials}
    for r in records:
        required={"plan_id","trial_id","attempt","verdict","final","usage"}
        permitted=required|{"elapsed_ms","source_sha256","feedback_sha256"}
        if type(r) is not dict or not required<=set(r)<=permitted:raise ValueError("Invalid record fields")
        if r["plan_id"]!=plan["plan_id"]:raise ValueError("Record plan mismatch")
        id=r["trial_id"]
        if id not in trials:raise ValueError(f"Unknown trial: {id}")
        if type(r["attempt"]) is not int or not 1<=r["attempt"]<=plan["max_attempts"]:raise ValueError("Invalid attempt")
        if r["verdict"] not in VERDICTS or type(r["final"]) is not bool:raise ValueError("Invalid verdict/final")
        if r["verdict"]=="pass" and not r["final"]:raise ValueError("Pass must be final")
        if r["attempt"]==plan["max_attempts"] and not r["final"]:raise ValueError("Last allowed attempt must be final")
        u=r["usage"]
        if u is not None:
            if type(u) is not dict or not set(u)<=USAGE_FIELDS or not all(nonnegative(x) for x in u.values()):raise ValueError("Invalid usage")
            if u.get("input_tokens") is not None and u.get("cached_input_tokens") is not None and u["cached_input_tokens"]>u["input_tokens"]:raise ValueError("Cached tokens exceed input")
        if not nonnegative(r.get("elapsed_ms")):raise ValueError("Invalid elapsed_ms")
        for field in ("source_sha256","feedback_sha256"):
            if field in r and r[field] is not None and (type(r[field]) is not str or len(r[field])!=64 or any(c not in "0123456789abcdef" for c in r[field])):raise ValueError("Invalid hash")
        by_id[id].append(r)
    for id,rows in by_id.items():
        rows.sort(key=lambda r:r["attempt"])
        if [r["attempt"] for r in rows]!=list(range(1,len(rows)+1)):raise ValueError(f"Missing or duplicate attempt: {id}")
        if any(r["final"] for r in rows[:-1]):raise ValueError(f"Attempt after final record: {id}")
    def aggregate(ids):
        groups=[by_id[id] for id in ids]
        rows=[r for g in groups for r in g]
        done=sum(bool(g and g[-1]["final"]) for g in groups)
        first=sum(bool(g and g[0]["verdict"]=="pass") for g in groups)
        passed=sum(bool(g and g[-1]["verdict"]=="pass") for g in groups)
        usage={}
        for field in sorted(USAGE_FIELDS):
            values=[(r["usage"] or {}).get(field) for r in rows]
            known=[v for v in values if v is not None]
            usage[field]={"known_sum":sum(known) if known else None,"known_attempts":len(known),
                          "missing_attempts":len(values)-len(known),
                          "total_for_all_scheduled_trials":sum(known) if done==len(groups) and len(known)==len(values) and values else None}
        return {"scheduled":len(groups),"started":sum(bool(g) for g in groups),"completed":done,
                "pending":len(groups)-done,"first_pass":first,"final_pass":passed,
                "final_fail":done-passed,"attempts":len(rows),"repair_attempts":sum(max(0,len(g)-1) for g in groups),
                "first_pass_rate_assigned":first/len(groups) if groups else None,"final_pass_rate_assigned":passed/len(groups) if groups else None,
                "usage":usage,
                "observed_output_budget_exceeded":sum((r["usage"] or {}).get("output_tokens") is not None and r["usage"]["output_tokens"]>plan["max_output_tokens"] for r in rows)}
    languages={t["language"] for t in trials.values()}
    return {"plan_id":plan["plan_id"],"kind":plan["kind"],"provider":plan["provider"],"model":plan["model"],
            "corpus":plan["corpus"],"usage_provenance":"caller-supplied; not independently verified",
            "total":aggregate(list(trials)),"by_language":{l:aggregate([k for k,t in trials.items() if t["language"]==l]) for l in sorted(languages)}}

def read_text(path):
    with Path(path).open("rb") as f:raw=f.read(MAX_FILE+1)
    if len(raw)>MAX_FILE:raise ValueError("Input file exceeds 32 MiB")
    return raw.decode("utf-8")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    p=sub.add_parser("plan")
    p.add_argument("--provider",required=True);p.add_argument("--model",required=True)
    p.add_argument("--task",action="append");p.add_argument("--language",choices=("evo","python"),action="append")
    p.add_argument("--seed",type=int,default=17);p.add_argument("--repeats",type=int,default=3)
    p.add_argument("--max-attempts",type=int,default=3);p.add_argument("--max-output-tokens",type=int,default=4096)
    p.add_argument("--kind",choices=("synthetic","model"),default="synthetic")
    p.add_argument("--guide-style",choices=("quick","compact","adaptive","selective","lean","full"),default="quick");p.add_argument("--repair-style",choices=("legacy","compact","focused","escalating","lean-escalating"),default="legacy");p.add_argument("--settings",type=Path);p.add_argument("--out",type=Path,required=True)
    p=sub.add_parser("prompt");p.add_argument("plan",type=Path);p.add_argument("trial_id")
    p=sub.add_parser("summarize");p.add_argument("plan",type=Path);p.add_argument("records",type=Path);p.add_argument("--out",type=Path)
    try:
        ns=parser.parse_args()
        if ns.command=="plan":
            manifest,tasks,_,_=load_suite()
            settings=json.loads(read_text(ns.settings)) if ns.settings else None
            plan=make_plan(manifest,tasks,provider=ns.provider,model=ns.model,languages=ns.language or ("evo","python"),
                           repeats=ns.repeats,seed=ns.seed,max_attempts=ns.max_attempts,max_output_tokens=ns.max_output_tokens,
                           settings=settings,kind=ns.kind,task_ids=ns.task,guide_style=ns.guide_style,repair_style=ns.repair_style)
            ns.out.write_text(json.dumps(plan,ensure_ascii=False,indent=2)+"\n")
            print(json.dumps({"plan_id":plan["plan_id"],"trials":len(plan["trials"]),"kind":plan["kind"]}))
        elif ns.command=="prompt":
            plan=json.loads(read_text(ns.plan));trial=validate_plan(plan)[ns.trial_id]
            print(plan["prompts"][trial["prompt_key"]]["text"],end="")
        else:
            plan=json.loads(read_text(ns.plan));records=[json.loads(line) for line in read_text(ns.records).splitlines() if line.strip()]
            result=summarize(plan,records);text=json.dumps(result,ensure_ascii=False,indent=2)+"\n"
            if ns.out:ns.out.write_text(text)
            print(text,end="")
        return 0
    except (ValueError,TypeError,KeyError,OSError) as exc:
        print(f"EVO-Bench trials: {exc}",file=sys.stderr);return 1
if __name__=="__main__":sys.exit(main())
