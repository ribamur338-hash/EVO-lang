"""Fixed generation references and local prompt-token measurements."""
import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
STYLES=("quick","compact","adaptive","selective","lean","full")
# Category-level selection; never inspect reference solutions, cases or answers.
SECTIONS={
    "algorithms":("Core","Collections","Graphs","Dynamic programming","Numeric","Text"),
    "data":("Core","Collections","Graphs","Dynamic programming","Numeric"),
    "math":("Core","Collections","Graphs","Dynamic programming","Numeric"),
    "modules":("Core","Collections","Text","Modules","Contracts and errors"),
    "text_json":("Core","Collections","Text"),
    "repair":("Core","Collections","Graphs","Dynamic programming","Numeric","Text","Modules","Contracts and errors"),
}

def compact_sections():
    text=(ROOT/"AI_COMPACT.md").read_text(encoding="utf-8")
    intro,*parts=text.split("\n## ")
    sections={}
    for part in parts:
        name,body=part.split("\n",1)
        if name in sections:raise ValueError("Duplicate guide section")
        sections[name]="## "+name+"\n"+body.rstrip()+"\n"
    if set(sections)!=set(SECTIONS["repair"]):raise ValueError("Guide sections changed")
    return intro.rstrip()+"\n",sections

def guide(style,category=None,*,task=None):
    if style not in STYLES:raise ValueError("Unknown guide style")
    if style in ("quick","full"):
        return (ROOT/("AI_QUICK.md" if style=="quick" else "AI_GUIDE.md")).read_text(encoding="utf-8")
    if style=="compact":return (ROOT/"AI_COMPACT.md").read_text(encoding="utf-8")
    if style in ("selective","lean"):
        if task is None:raise ValueError("Task guide requires task text and mode")
        if style=="lean":from evo_bench.lean import render
        else:from evo_bench.selective import render
        return render(task.get("prompt"),category,task.get("mode"))
    intro,sections=compact_sections()
    selected=SECTIONS.get(category)
    if selected is None:raise ValueError("Adaptive guide requires supported public category")
    return intro+"".join(sections[s] for s in selected)

def measure():
    import tiktoken
    from evo_bench.runner import load_suite,render_prompt
    manifest,tasks,_,refs=load_suite()
    from evo_bench.selective import select
    selection={}
    for tid,t in tasks.items():
        cards,reason=select(t["prompt"],t["category"],t["mode"])
        selection[tid]={"cards":list(cards),"fallback":reason}
    result={"selective_trace":selection,"corpus":manifest["version"],"tokenizer_version":tiktoken.__version__,
            "kind":"offline_prompt_text_counts_not_model_usage","encodings":{}}
    for name in ("o200k_base","cl100k_base"):
        enc=tiktoken.get_encoding(name)
        def count(s):return len(enc.encode_ordinary(s))
        rows={}
        for tid,t in tasks.items():
            row={"category":t["category"],"python":count(render_prompt(t,"python")),
                 "evo_no_guide":count(render_prompt(t,"evo"))}
            for style in STYLES:row[style]=count(render_prompt(t,"evo",guide=style))
            row["evo_reference_source"]=sum(count(s) for s in refs[tid]["evo"].values())
            row["python_reference_source"]=sum(count(s) for s in refs[tid]["python"].values())
            rows[tid]=row
        keys= ("python","evo_no_guide",*STYLES,"evo_reference_source","python_reference_source")
        def totals(ids):
            ids=list(ids)
            return {k:sum(rows[i][k] for i in ids) for k in keys}
        agg=totals(tasks)
        result["encodings"][name]={"guide_tokens":{s:count(guide(s)) for s in ("quick","compact","full")},
             "totals":agg,"categories":{c:totals(i for i,t in tasks.items() if t["category"]==c) for c in manifest["categories"]},"tasks":rows}
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path);a=p.parse_args()
    result=measure()
    if a.out:a.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:{f:v for f,v in r.items() if f in ("totals","guide_tokens")} for k,r in result["encodings"].items()},indent=2))
if __name__=="__main__":main()
