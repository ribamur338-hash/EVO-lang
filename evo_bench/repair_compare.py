"""Compare retry-context arms, with identical first-attempt prompts."""
import argparse
from pathlib import Path
from evo_bench.campaign import read,write
from evo_bench.runner import load_suite,render_prompt
from evo_bench.trials import digest,summarize

def compare(reports):
    if len(reports)<2:raise ValueError("At least two repair reports required")
    base=reports[0]["plan"];image=reports[0]["image"]
    fields=("kind","corpus_sha256","provider","model","settings","prompts","seed","repeats","max_attempts","max_output_tokens")
    def keys(p):return {(t["task"],t["language"],t["repeat"]) for t in p["trials"]}
    expected=keys(base)
    if base["max_attempts"]<2:raise ValueError("At least two attempts required")
    if {l for _,l,_ in expected}!={"evo","python"} or any((t,"evo",r) not in expected or (t,"python",r) not in expected for t,_,r in expected):raise ValueError("Paired languages required")
    _,tasks,_,_=load_suite()
    arms=[];outcomes=[];styles=set();observed=set()
    for report in reports:
        plan=report["plan"];style=plan.get("repair_style","legacy")
        if style in styles or style not in ("legacy","compact","focused","escalating","lean-escalating"):raise ValueError("Duplicate or unknown repair style")
        styles.add(style)
        if report["image"]!=image or any(plan[f]!=base[f] for f in fields) or keys(plan)!=expected:raise ValueError("Repair arms not matched")
        if report["campaign_id"]!=digest({"plan":plan,"image":image}):raise ValueError("Campaign identity mismatch")
        if len(report.get("observed_model_ids",[]))>1:raise ValueError("Model changed within arm")
        observed.update(report.get("observed_model_ids",[]))
        if style=="focused":
            for t in plan["trials"]:
                expected_prompt=render_prompt(tasks[t["task"]],t["language"],guide="adaptive" if t["language"]=="evo" else False)
                if plan["repair_prompts"][t["prompt_key"]]["text"]!=expected_prompt:raise ValueError("Focused prompt mismatch")
        if style in ("escalating","lean-escalating"):
            from evo_bench.repair_context import freeze_escalating
            for t in plan["trials"]:
                expected_context=freeze_escalating(tasks[t["task"]],t["language"],compact_cards=style=="lean-escalating")
                if plan["retry_contexts"][t["prompt_key"]]!=expected_context:raise ValueError("Escalating context mismatch")
        summary=summarize(plan,report["records"])
        if summary!=report["summary"]:raise ValueError("Summary mismatch")
        rec={t["id"]:[] for t in plan["trials"]}
        for r in report["records"]:rec[r["trial_id"]].append(r)
        paired={}
        for t in plan["trials"]:
            rows=sorted(rec[t["id"]],key=lambda r:r["attempt"])
            paired[(t["task"],t["language"],t["repeat"])]=None if not rows or not rows[-1]["final"] else rows[-1]["verdict"]=="pass"
        outcomes.append(paired)
        arms.append({"style":style,"campaign_id":report["campaign_id"],"by_language":summary["by_language"]})
    if len(observed)>1:raise ValueError("Returned model identity differs between arms")
    comparisons=[]
    for arm,other in zip(arms[1:],outcomes[1:]):
        pairs={}
        for lang in ("evo","python"):
            counts={"both_pass":0,"baseline_only":0,"candidate_only":0,"neither_pass":0,"pending":0}
            for k in expected:
                if k[1]!=lang:continue
                a,b=outcomes[0][k],other[k]
                counts["pending" if a is None or b is None else "both_pass" if a and b else "baseline_only" if a else "candidate_only" if b else "neither_pass"]+=1
            pairs[lang]=counts
        comparisons.append({"baseline":arms[0]["style"],"candidate":arm["style"],"paired_final":pairs})
    return {"kind":base["kind"],"provider":base["provider"],"model":base["model"],"image":image,"arms":arms,"comparisons":comparisons,
            "note":"Caller-supplied evidence. No independent verification; select shorter repair context only after model accuracy/usage validation."}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("reports",type=Path,nargs="+");p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:write(a.out,compare([read(path) for path in a.reports]));return 0
    except (ValueError,TypeError,KeyError,OSError) as exc:p.error(str(exc))
if __name__=="__main__":main()
