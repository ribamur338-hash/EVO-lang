"""Measure reference-source changes on unchanged 0.18 tasks and cases."""
import argparse
import hashlib
import json
from pathlib import Path
from evo_bench.runner import load_suite,SUITE

def compare():
    import tiktoken
    manifest,tasks,_,refs=load_suite()
    old=json.loads((SUITE/"manifest_0.18.json").read_text())
    raw=(SUITE/"references_0.18.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=old["sha256"]["references.json"]:
        raise ValueError("Historical reference hash mismatch")
    if any(old["sha256"][n]!=manifest["sha256"][n] for n in ("tasks.json","cases.json")):
        raise ValueError("Tasks or cases changed")
    baseline=json.loads(raw)
    if baseline.keys()!=refs.keys() or any(baseline[k]["python"]!=refs[k]["python"] for k in refs):
        raise ValueError("Python references or task IDs changed")
    changes=[k for k in refs if refs[k]["evo"]!=baseline[k]["evo"]]
    result={"baseline":old["version"],"current":manifest["version"],"tokenizer_version":tiktoken.__version__,
            "unchanged_tasks_cases_python":True,"changed_evo_tasks":changes,"encodings":{}}
    for name in ("o200k_base","cl100k_base"):
        enc=tiktoken.get_encoding(name)
        def count(files):return sum(len(enc.encode_ordinary(s)) for s in files.values())
        rows={k:{"evo_018":count(baseline[k]["evo"]),"evo_019":count(refs[k]["evo"]),"python":count(refs[k]["python"])} for k in tasks}
        def aggregate(ids):
            return {f:sum(rows[k][f] for k in ids) for f in ("evo_018","evo_019","python")}
        cats={cat:aggregate([k for k,t in tasks.items() if t["category"]==cat]) for cat in manifest["categories"]}
        result["encodings"][name]={"total":aggregate(list(tasks)),"categories":cats,
            "wins":sum(r["evo_019"]<r["python"] for r in rows.values()),
            "ties":sum(r["evo_019"]==r["python"] for r in rows.values()),
            "losses":sum(r["evo_019"]>r["python"] for r in rows.values()),"tasks":rows}
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path);args=parser.parse_args()
    result=compare()
    if args.out:args.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:{f:v for f,v in r.items() if f!="tasks"} for k,r in result["encodings"].items()},indent=2))

if __name__=="__main__":main()
