"""One-request OpenAI Responses pilot; never executes model output."""
import argparse
import json
import os
import sys
import time
from pathlib import Path
from evo_bench.runner import load_suite,check_files,reject_constant
from evo_bench.trials import validate_plan,read_text,digest,nonnegative

MAX_RESPONSE=2*1024*1024

def request_for(plan,trial_id):
    trials=validate_plan(plan)
    if plan["kind"]!="model" or plan["provider"]!="openai":
        raise ValueError("A model plan with provider openai is required")
    if plan["max_attempts"]!=1:raise ValueError("First-attempt pilot requires --max-attempts 1")
    if plan["max_output_tokens"]>8192:raise ValueError("Pilot output limit is at most 8192 tokens")
    settings=plan["settings"]
    if settings:raise ValueError("Pilot requires empty settings; provider defaults apply")
    trial=trials[trial_id]
    manifest,tasks,_,_=load_suite()
    if plan["corpus_sha256"]!=manifest["sha256"]:raise ValueError("Corpus hash mismatch")
    if trial["task"] not in tasks or trial["language"] not in ("evo","python"):raise ValueError("Unsupported trial")
    prompt=plan["prompts"][trial["prompt_key"]]["text"]
    if len(prompt.encode())>64*1024:raise ValueError("Prompt exceeds 64 KiB")
    return {"model":plan["model"],"input":prompt,"max_output_tokens":plan["max_output_tokens"],"store":False}

def unique_pairs(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError("Duplicate JSON key")
        result[k]=v
    return result

def parse_response(plan,trial_id,response):
    trial=validate_plan(plan)[trial_id]
    _,tasks,_,_=load_suite()
    raw_usage=response.get("usage") or {}
    details=raw_usage.get("input_tokens_details") or {}
    usage={"input_tokens":raw_usage.get("input_tokens"),"output_tokens":raw_usage.get("output_tokens"),
           "cached_input_tokens":details.get("cached_tokens"),"cost_microusd":None}
    if not all(nonnegative(x) for x in usage.values()):raise ValueError("Invalid reported usage")
    if usage["input_tokens"] is not None and usage["cached_input_tokens"] is not None and usage["cached_input_tokens"]>usage["input_tokens"]:raise ValueError("Invalid cached usage")
    result={"response_id":response.get("id"),"returned_model":response.get("model"),"provider_status":response.get("status"),
            "usage":usage,"candidate":None,"candidate_status":"provider_incomplete"}
    if response.get("status")!="completed":return result
    text=[]
    for item in response.get("output",[]):
        if item.get("type")=="reasoning":continue
        if item.get("type")!="message":result["candidate_status"]="unexpected_output";return result
        for part in item.get("content",[]):
            if part.get("type")!="output_text":result["candidate_status"]="unexpected_output";return result
            text.append(part["text"])
    try:
        files=json.loads("".join(text),object_pairs_hook=unique_pairs,parse_constant=reject_constant)
        if type(files) is not dict:raise ValueError("Candidate must be a JSON object")
        check_files(tasks[trial["task"]],trial["language"],files)
    except (ValueError,TypeError,RecursionError):result["candidate_status"]="invalid_candidate";return result
    result.update(candidate=files,candidate_status="ready");return result

def live_request(request):
    # Explicitly use the official endpoint, no automatic retries or custom tools.
    from openai import OpenAI
    key=os.environ.get("OPENAI_API_KEY")
    if not key:raise ValueError("OPENAI_API_KEY not configured")
    with OpenAI(api_key=key,base_url="https://api.openai.com/v1",max_retries=0,timeout=90) as client:
        return client.responses.create(**request).model_dump(mode="json")

def generate(plan,trial_id,out,*,send=live_request):
    request=request_for(plan,trial_id)
    receipt={"plan_id":plan["plan_id"],"trial_id":trial_id,"attempt":1,"request":request,"state":"started"}
    # Reserve path before billing. A failed/interrupted call is not safe to retry blindly.
    with out.open("x",encoding="utf-8") as f:json.dump(receipt,f);f.flush();os.fsync(f.fileno())
    start=time.monotonic()
    try:
        response=send(request)
        if len(json.dumps(response).encode())>MAX_RESPONSE:raise ValueError("Response exceeds receipt limit")
        receipt.update(raw_response=response,result=parse_response(plan,trial_id,response),state="received")
    except Exception as exc:
        # Never echo exception body, which could contain credentials.
        receipt.update(state="uncertain",error_type=type(exc).__name__)
    receipt["elapsed_ms"]=round((time.monotonic()-start)*1000)
    # Exclusive sibling, then atomic replacement of reservation. Failed save
    # leaves reservation as evidence an API request may already have occurred.
    temp=out.with_name(out.name+".tmp")
    with temp.open("x",encoding="utf-8") as f:json.dump(receipt,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
    temp.replace(out)
    return receipt

def validate_receipt(plan,receipt):
    if receipt["plan_id"]!=plan["plan_id"] or receipt["attempt"]!=1:raise ValueError("Receipt plan/attempt mismatch")
    if receipt["request"]!=request_for(plan,receipt["trial_id"]):raise ValueError("Receipt request mismatch")
    if receipt["state"]!="received":raise ValueError("Uncertain request: inspect provider records manually")
    result=parse_response(plan,receipt["trial_id"],receipt["raw_response"])
    if result!=receipt["result"]:raise ValueError("Receipt result mismatch")
    return result

def ledger_record(plan,receipt,grade=None):
    result=validate_receipt(plan,receipt)
    trial=validate_plan(plan)[receipt["trial_id"]]
    record={"plan_id":plan["plan_id"],"trial_id":receipt["trial_id"],"attempt":1,
            "verdict":"error","final":True,"usage":result["usage"],"elapsed_ms":receipt["elapsed_ms"]}
    if result["candidate_status"]=="ready":
        if grade is None:raise ValueError("Ready candidate requires external grade")
        _,_,cases,_=load_suite()
        source_hash=digest(result["candidate"])
        if (grade.get("task"),grade.get("language"),grade.get("source_sha256"))!=(trial["task"],trial["language"],source_hash):
            raise ValueError("Grade candidate identity mismatch")
        if grade.get("backend")!="rootless-podman-experimental":raise ValueError("Unexpected grade backend")
        rows=grade["cases"]
        allowed={"pass","wrong_output","runtime_error","invalid_json","timeout","output_limit"}
        if len(rows)!=len(cases[trial["task"]]) or grade["total"]!=len(rows) or any(r["verdict"] not in allowed for r in rows):
            raise ValueError("Invalid case verdicts")
        passed=sum(r["verdict"]=="pass" for r in rows)
        if passed!=grade["passed"]:raise ValueError("Grade counts inconsistent")
        record.update(source_sha256=source_hash,feedback_sha256=digest(grade),
                      verdict="pass" if passed==len(rows) else "timeout" if any(r["verdict"]=="timeout" for r in rows) else "fail")
    elif result["candidate_status"]=="invalid_candidate":record["verdict"]="fail"
    return record

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="cmd",required=True)
    for name in ("request","generate","extract","record"):
        q=sub.add_parser(name);q.add_argument("plan",type=Path)
        q.add_argument("trial" if name in ("request","generate") else "receipt",type=str if name in ("request","generate") else Path)
        if name!="request":q.add_argument("--out",type=Path,required=True)
        if name=="generate":q.add_argument("--live",action="store_true")
        if name=="record":q.add_argument("--grade",type=Path)
    a=p.parse_args()
    try:
        plan=json.loads(read_text(a.plan))
        if a.cmd=="request":print(json.dumps(request_for(plan,a.trial),indent=2));return 0
        if a.cmd=="generate":
            if not a.live:raise ValueError("Explicit --live required: one billable request; use request for preview")
            if not os.environ.get("OPENAI_API_KEY"):raise ValueError("OPENAI_API_KEY not configured")
            receipt=generate(plan,a.trial,a.out)
            print(json.dumps({"state":receipt["state"],"trial_id":a.trial}))
            return int(receipt["state"]!="received")
        receipt=json.loads(read_text(a.receipt))
        if a.cmd=="extract":
            result=validate_receipt(plan,receipt)
            if result["candidate_status"]!="ready":raise ValueError("No valid candidate")
            value=result["candidate"]
        else:value=ledger_record(plan,receipt,json.loads(read_text(a.grade)) if a.grade else None)
        with a.out.open("x",encoding="utf-8") as f:json.dump(value,f,ensure_ascii=False);f.write("\n")
        return 0
    except (ValueError,TypeError,KeyError,OSError) as exc:
        print(f"EVO model: {exc}",file=sys.stderr);return 2

if __name__=="__main__":sys.exit(main())
