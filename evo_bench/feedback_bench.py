"""Measure compact diagnostic and retry text, not model repair performance."""
import argparse
import json
from pathlib import Path
from evo_validate import validate,format_plain
from evo_feedback import format_packet,format_brief,decode
from evo_bench.runner import load_suite
from evo_bench.trials import make_plan
from evo_bench.repair_context import STYLES,repair_text

FAULTS={
    "valid":"print 1", "incomplete":"fn f(x)=>", "missing_colon":"if true\n    print 1",
    "invalid_char":"print $","bad_index":"print xs[","chain":"print 1<2<3",
    "imports":"import absent","json_read":'print json.read("x")',
    "names":'print open("x"),eval("1"),globals()',"attribute":'print "x".format(1)',
    "file_write":'write_text("x","y")',"math":"import math",
    "alias":'j=json\nprint j.read("x")',"reflection":'print getattr(json,"read")',
    "multiline":'print open("x")\nprint eval("1")\nprint csv.read("x")',
}

def measure():
    import tiktoken
    man,tasks,_,refs=load_suite()
    reports={"kind":"offline_text_measurements_not_model_usage","tokenizer_version":tiktoken.__version__,"corpus":man["version"],"encodings":{}}
    # Fixed initial quick guide, all pairs. The known-broken starter subset
    # supplies real faulty sources; other references are length proxies only.
    plans={s:make_plan(man,tasks,provider="openai",model="fixture",repeats=1,guide_style="quick",repair_style=s) for s in STYLES}
    lookup={(t["task"],t["language"]):t for t in plans["legacy"]["trials"]}
    for name in ("o200k_base","cl100k_base"):
        enc=tiktoken.get_encoding(name)
        def count(s):return len(enc.encode_ordinary(s))
        diagnostics=[]
        for label,source in FAULTS.items():
            r=validate(source,data=True);packet=format_packet(r)
            assert decode(json.loads(packet))==r
            texts={"json":json.dumps(r,ensure_ascii=False,separators=(",",":")),"plain":format_plain(r),"brief":format_brief(r),"packet":packet}
            diagnostics.append({"fixture":label,"tokens":{k:count(v) for k,v in texts.items()}})
        rows=[]
        for (tid,language),trial in lookup.items():
            task=tasks[tid]
            source=task["starter"][language] if task["mode"]=="repair" else refs[tid][language]
            prior={"record":{"verdict":"fail","attempt":1},"result":{"candidate":source}}
            first=repair_text(plans["legacy"],trial)
            texts={s:repair_text(plans[s],trial,prior) for s in STYLES}
            assert all(repair_text(plans[s],trial)==first for s in STYLES)
            rows.append({"task":tid,"language":language,"source_kind":"known_broken_starter" if task["mode"]=="repair" else "reference_length_proxy",
                         "tokens":{s:count(texts[s]) for s in STYLES}})
        # Repeat failures and timeouts deliberately use broader context. Count
        # complete second-retry and two-retry text, not estimated billing.
        escalation=[]
        for (tid,language),trial in lookup.items():
            task=tasks[tid]
            source=task["starter"][language] if task["mode"]=="repair" else refs[tid][language]
            prior={"record":{"verdict":"fail","attempt":2},"result":{"candidate":source}}
            timeout={"record":{"verdict":"timeout","attempt":1},"result":{"candidate":source}}
            escalation.append({"task":tid,"language":language,"source_kind":"known_broken_starter" if task["mode"]=="repair" else "reference_length_proxy",
                               "repeat_tokens":{s:count(repair_text(plans[s],trial,prior)) for s in STYLES},
                               "timeout_tokens":{s:count(repair_text(plans[s],trial,timeout)) for s in STYLES}})
        invalid=[]
        for language in ("evo","python"):
            trial=lookup[("size",language)];prior={"record":{"verdict":"fail","attempt":1},"result":{"candidate":None}}
            invalid.append({"language":language,"tokens":{s:count(repair_text(plans[s],trial,prior)) for s in STYLES}})
        def total(rows,keys):return {k:sum(r["tokens"][k] for r in rows) for k in keys}
        reports["encodings"][name]={"diagnostic_totals":total(diagnostics,("json","plain","brief","packet")),"diagnostics":diagnostics,
             "retry_totals":{l:total([r for r in rows if r["language"]==l],STYLES) for l in ("evo","python")},
             "broken_starter_totals":{l:total([r for r in rows if r["language"]==l and r["source_kind"]=="known_broken_starter"],STYLES) for l in ("evo","python")},
             "invalid_candidate":invalid,"retries":rows,"escalation":escalation,
             "repeat_totals":{l:{s:sum(r["repeat_tokens"][s] for r in escalation if r["language"]==l) for s in STYLES} for l in ("evo","python")},
             "broken_starter_repeat_totals":{l:{s:sum(r["repeat_tokens"][s] for r in escalation if r["language"]==l and r["source_kind"]=="known_broken_starter") for s in STYLES} for l in ("evo","python")},
             "timeout_totals":{l:{s:sum(r["timeout_tokens"][s] for r in escalation if r["language"]==l) for s in STYLES} for l in ("evo","python")}}
    return reports

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path);a=p.parse_args()
    r=measure()
    if a.out:a.out.write_text(json.dumps(r,indent=2)+"\n")
    print(json.dumps({n:{k:v for k,v in e.items() if k.endswith("totals")} for n,e in r["encodings"].items()},indent=2))
if __name__=="__main__":main()
