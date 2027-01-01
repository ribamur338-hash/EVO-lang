"""Compare matched campaign reports without treating native tokenizers as equal."""
import argparse
import json
from pathlib import Path
from evo_bench.campaign import read,write
from evo_bench.trials import summarize,digest

def compare(reports):
    if len(reports)<2:raise ValueError("At least two campaign reports required")
    base=reports[0]["plan"];image=reports[0]["image"]
    fields=("kind","corpus_sha256","prompts","seed","repeats","max_attempts","max_output_tokens")
    def keys(p):return {(t["task"],t["language"],t["repeat"]) for t in p["trials"]}
    expected=keys(base)
    if {l for _,l,_ in expected}!={"evo","python"} or any((t,"evo",r) not in expected or (t,"python",r) not in expected for t,_,r in expected):raise ValueError("Both paired languages required")
    rows=[];ids=set()
    for report in reports:
        plan=report["plan"]
        if plan.get("repair_style","legacy")!= base.get("repair_style","legacy"):raise ValueError("Repair styles differ")
        if plan.get("repair_prompts")!= base.get("repair_prompts"):raise ValueError("Repair prompts differ")
        if plan.get("retry_contexts")!= base.get("retry_contexts"):raise ValueError("Retry contexts differ")
        if report["image"]!=image or any(plan[f]!=base[f] for f in fields) or keys(plan)!=expected:raise ValueError("Campaign arms not matched")
        identity=digest({"plan":plan,"image":image})
        if report["campaign_id"]!=identity or identity in ids:raise ValueError("Duplicate or mismatched campaign identity")
        ids.add(identity)
        summary=summarize(plan,report["records"])
        if summary!=report["summary"]:raise ValueError("Report summary mismatch")
        rec={t["id"]:[] for t in plan["trials"]}
        for r in report["records"]:rec[r["trial_id"]].append(r)
        by_key={(t["task"],t["language"],t["repeat"]):sorted(rec[t["id"]],key=lambda r:r["attempt"]) for t in plan["trials"]}
        paired={"both_pass":0,"evo_only":0,"python_only":0,"neither_pass":0,"pending":0}
        for task,lang,repeat in sorted(expected):
            if lang!="evo":continue
            a,b=(by_key[(task,l,repeat)] for l in ("evo","python"))
            if not (a and b and a[-1]["final"] and b[-1]["final"]):paired["pending"]+=1;continue
            x,y=a[-1]["verdict"]=="pass",b[-1]["verdict"]=="pass"
            paired["both_pass" if x and y else "evo_only" if x else "python_only" if y else "neither_pass"]+=1
        if len(report.get("observed_model_ids",[]))>1:raise ValueError("Multiple returned model IDs within campaign")
        rows.append({"observed_model_ids":report.get("observed_model_ids",[]),"provider":plan["provider"],"model":plan["model"],"settings":plan["settings"],"campaign_id":identity,"paired_final":paired,"by_language":summary["by_language"]})
    return {"kind":base["kind"],"evaluator_image":image,"corpus":base["corpus"],"pair_count":len(expected)//2,
            "note":"Caller-supplied evidence; native token usage is comparable within each model, not normalized across tokenizers. No independent verification.","models":rows}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("reports",type=Path,nargs="+");p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:write(a.out,compare([read(path) for path in a.reports]));return 0
    except (ValueError,KeyError,TypeError,OSError) as exc:p.error(str(exc))
if __name__=="__main__":raise SystemExit(main())
