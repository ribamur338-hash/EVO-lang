"""Resumable, one-request-at-a-time model/repair campaign; no code execution."""
import argparse
import json
import os
import sys
import time
from pathlib import Path
from evo_bench import model,ollama
from evo_bench.runner import load_suite,check_files,reject_constant
from evo_bench.trials import canonical,digest,read_text,validate_plan,summarize,nonnegative
from evo_bench.isolated import IMAGE

def read(path):return json.loads(read_text(path))
def write(path,value):
    with path.open("x",encoding="utf-8") as f:
        json.dump(value,f,ensure_ascii=False,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())

def validate(plan,image):
    trials=validate_plan(plan)
    manifest,tasks,_,_=load_suite()
    if plan["corpus_sha256"]!=manifest["sha256"]:raise ValueError("Corpus mismatch")
    if not IMAGE.fullmatch(image):raise ValueError("Pin the local reviewed evaluator image ID")
    if plan["max_attempts"]>5 or plan["max_output_tokens"]>8192:raise ValueError("Campaign cap: 5 attempts, 8192 output tokens per request")
    if plan["kind"] not in ("model","synthetic"):raise ValueError("Unknown campaign kind")
    if plan["provider"]=="ollama":ollama.settings_for(plan)
    elif plan["provider"]!="openai" or plan["settings"]:raise ValueError("Use Ollama or OpenAI with empty settings")
    for tid,t in trials.items():
        if not tid.startswith("T") or not tid[1:].isdigit() or len(tid)!=5 or t["task"] not in tasks or t["language"] not in ("python","evo"):
            raise ValueError("Invalid scheduled trial")
    return trials

def init(root,plan,image):
    validate(plan,image)
    root.mkdir();meta={"plan":plan,"image":image};meta["campaign_id"]=digest(meta)
    write(root/"campaign.json",meta)
    return meta

def metadata(root):
    meta=read(root/"campaign.json")
    if meta["campaign_id"]!=digest({k:v for k,v in meta.items() if k!="campaign_id"}):raise ValueError("Campaign identity mismatch")
    validate(meta["plan"],meta["image"])
    return meta

def request_for(plan,trial,previous=None):
    text=plan["prompts"][trial["prompt_key"]]["text"]
    if previous:
        # No expected values, inputs, stderr or arbitrary evaluator diagnostics.
        candidate=previous["result"]["candidate"]
        feedback=previous["record"]["verdict"]
        text+="\nPrevious attempt verdict: "+feedback+". Return a corrected complete JSON file map."
        if candidate is not None:text+="\nPrevious source:\n"+canonical(candidate).decode()
        else:text+="\nPrevious response did not contain a valid complete file map."
    if len(text.encode())>64*1024:raise ValueError("Combined repair prompt exceeds 64 KiB")
    if plan["provider"]=="ollama":return ollama.request_for(plan,text)
    return {"model":plan["model"],"input":text,"max_output_tokens":plan["max_output_tokens"],"store":False}

def parse(plan,trial,response):
    if plan["provider"]=="openai":return model.parse_response(plan,trial["id"],response)
    _,tasks,_,_=load_suite()
    usage={"input_tokens":response.get("prompt_eval_count"),"output_tokens":response.get("eval_count"),
           "cached_input_tokens":response.get("prompt_eval_cached_count"),"cost_microusd":None}
    if not all(nonnegative(x) for x in usage.values()):raise ValueError("Bad usage")
    if usage["input_tokens"] is not None and usage["cached_input_tokens"] is not None and usage["cached_input_tokens"]>usage["input_tokens"]:raise ValueError("Bad cached usage")
    result={"returned_model":response.get("model"),"provider_status":response.get("done_reason"),
            "candidate_status":"provider_incomplete","candidate":None,"usage":usage}
    if response.get("model")!=plan["model"]:raise ValueError("Returned model mismatch")
    if response.get("done") is not True:return result
    try:
        files=json.loads(response["response"],object_pairs_hook=model.unique_pairs,parse_constant=reject_constant)
        if type(files) is not dict:raise ValueError("Not a file map")
        check_files(tasks[trial["task"]],trial["language"],files)
    except (ValueError,TypeError,KeyError,RecursionError):result["candidate_status"]="invalid_candidate";return result
    result.update(candidate_status="ready",candidate=files);return result

def record_for(meta,trial,attempt,result,elapsed,grade):
    plan=meta["plan"];status=result["candidate_status"]
    r={"plan_id":plan["plan_id"],"trial_id":trial["id"],"attempt":attempt,"verdict":"error",
       "final":True,"usage":result["usage"],"elapsed_ms":elapsed}
    if status=="ready":
        if grade is None:raise ValueError("External grade required")
        _,tasks,cases,_=load_suite();tid=trial["task"]
        source=digest(result["candidate"])
        expect=(tid,trial["language"],source,meta["image"],digest(tasks[tid]),digest(cases[tid]),"rootless-podman-experimental")
        actual=tuple(grade.get(k) for k in ("task","language","source_sha256","image","task_sha256","case_set_sha256","backend"))
        if actual!=expect:raise ValueError("Grade identity mismatch")
        rows=grade["cases"]
        allowed={"pass","wrong_output","runtime_error","invalid_json","timeout","output_limit"}
        if len(rows)!=len(cases[tid]) or grade["total"]!=len(rows) or any(row["verdict"] not in allowed for row in rows):raise ValueError("Invalid grade cases")
        passed=sum(row["verdict"]=="pass" for row in rows)
        if grade["passed"]!=passed:raise ValueError("Invalid grade counts")
        verdict="pass" if passed==len(rows) else "timeout" if any(row["verdict"]=="timeout" for row in rows) else "fail"
        r.update(verdict=verdict,source_sha256=source,feedback_sha256=digest(grade))
    elif status=="invalid_candidate" or status=="unexpected_output":
        if grade is not None:raise ValueError("Unexpected grade for invalid candidate")
        r["verdict"]="fail"
    elif grade is not None:raise ValueError("Unexpected grade")
    r["final"]=r["verdict"] in ("pass","error") or attempt==plan["max_attempts"]
    return r

def paths(root,trial,n):
    stem=f"{trial['id']}-{n}"
    return root/(stem+".receipt.json"),root/(stem+".grade.json")

def state(root,meta):
    plan=meta["plan"];records=[];next_step=None;seen=set()
    for trial in plan["trials"]:
        previous=None
        for n in range(1,plan["max_attempts"]+1):
            receipt_path,grade_path=paths(root,trial,n)
            if not receipt_path.exists():
                if grade_path.exists():raise ValueError("Orphan grade")
                if next_step is None:next_step=("generate",trial,n,previous)
                break
            seen.add(receipt_path)
            receipt=read(receipt_path)
            if (receipt["campaign_id"],receipt["trial_id"],receipt["attempt"],receipt["request"])!=(meta["campaign_id"],trial["id"],n,request_for(plan,trial,previous)):
                raise ValueError("Receipt identity mismatch")
            if receipt["state"]!="received":
                if next_step is None:next_step=("uncertain",trial,n,None)
                break
            result=parse(plan,trial,receipt["raw_response"])
            if result!=receipt["result"]:raise ValueError("Receipt result mismatch")
            if result["candidate_status"]=="ready" and not grade_path.exists():
                if next_step is None:next_step=("grade",trial,n,result)
                break
            if grade_path.exists():seen.add(grade_path)
            grade=read(grade_path) if grade_path.exists() else None
            record=record_for(meta,trial,n,result,receipt["elapsed_ms"],grade)
            records.append(record)
            previous={"result":result,"record":record}
            if record["final"]:break
    if any(p not in seen for pattern in ("*.receipt.json","*.grade.json") for p in root.glob(pattern)):
        raise ValueError("Unexpected attempt or grade file")
    return next_step,records

def advance(root,meta,send=None):
    step,_=state(root,meta)
    if step is None or step[0]!="generate":raise ValueError("Next step is not generation")
    _,trial,n,previous=step;plan=meta["plan"];request=request_for(plan,trial,previous)
    if send is None:
        if plan["kind"]!="model":raise ValueError("Synthetic campaigns cannot call providers")
        send=(lambda r:ollama.generate(plan,r)) if plan["provider"]=="ollama" else model.live_request
    receipt_path,_=paths(root,trial,n)
    receipt={"campaign_id":meta["campaign_id"],"trial_id":trial["id"],"attempt":n,"request":request,"state":"started"}
    write(receipt_path,receipt);start=time.monotonic()
    try:
        raw=send(request)
        if len(canonical(raw))>model.MAX_RESPONSE:raise ValueError("Response too large")
        result=parse(plan,trial,raw)
        receipt.update(raw_response=raw,result=result,state="received")
    except Exception as exc:receipt.update(state="uncertain",error_type=type(exc).__name__)
    receipt["elapsed_ms"]=round((time.monotonic()-start)*1000)
    temp=receipt_path.with_suffix(".tmp");write(temp,receipt);temp.replace(receipt_path)
    return receipt
def import_grade(root,meta,grade):
    step,_=state(root,meta)
    if step is None or step[0]!="grade":raise ValueError("Next step is not grading")
    _,trial,n,result=step;receipt_path,grade_path=paths(root,trial,n)
    record_for(meta,trial,n,result,read(receipt_path)["elapsed_ms"],grade)
    write(grade_path,grade)
def report(root,meta):
    _,records=state(root,meta)
    returned=sorted({r["result"]["returned_model"] for p in root.glob("*.receipt.json") for r in [read(p)] if r["state"]=="received" and isinstance(r["result"].get("returned_model"),str)})
    return {"observed_model_ids":returned,"campaign_id":meta["campaign_id"],"image":meta["image"],"plan":meta["plan"],"records":records,
            "summary":summarize(meta["plan"],records)}

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    for name in ("init","next","generate","extract","grade","report"):
        q=sub.add_parser(name);q.add_argument("root",type=Path)
        if name=="init":q.add_argument("plan",type=Path);q.add_argument("--image",required=True)
        if name=="generate":q.add_argument("--live",action="store_true")
        if name in ("extract","report"):q.add_argument("--out",type=Path,required=True)
        if name=="grade":q.add_argument("grade",type=Path)
    a=p.parse_args()
    try:
        if a.cmd=="init":init(a.root,read(a.plan),a.image);return 0
        meta=metadata(a.root);step,_=state(a.root,meta)
        if a.cmd=="next":
            value={"action":"complete"} if step is None else {"action":step[0],"trial":step[1],"attempt":step[2]}
            if step and step[0]=="generate":value["request"]=request_for(meta["plan"],step[1],step[3])
            print(json.dumps(value,ensure_ascii=False,indent=2))
        elif a.cmd=="generate":
            if not a.live:raise ValueError("Explicit --live required for one generation")
            if meta["plan"]["provider"]=="openai" and not os.getenv("OPENAI_API_KEY"):raise ValueError("OPENAI_API_KEY missing")
            receipt=advance(a.root,meta);print(receipt["state"]);return int(receipt["state"]!="received")
        elif a.cmd=="extract":
            if step is None or step[0]!="grade":raise ValueError("No candidate awaiting grade")
            write(a.out,step[3]["candidate"])
        elif a.cmd=="grade":import_grade(a.root,meta,read(a.grade))
        else:write(a.out,report(a.root,meta))
        return 0
    except (ValueError,TypeError,KeyError,OSError) as exc:print(f"EVO campaign: {exc}",file=sys.stderr);return 2

if __name__=="__main__":sys.exit(main())
