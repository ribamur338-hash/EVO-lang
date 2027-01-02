"""Measure reference-source changes on unchanged 0.18 tasks and cases."""
import argparse
import hashlib
import json
from pathlib import Path
from evo_bench.runner import load_suite,SUITE

def compare():
    import tiktoken
    manifest,tasks,_,refs=load_suite()
    baselines={}
    for version in ("0.18","0.19","0.24","0.27","0.28","0.29","0.30","0.31","0.32","0.33","0.34","0.35"):
        old=json.loads((SUITE/f"manifest_{version}.json").read_text())
        raw=(SUITE/f"references_{version}.json").read_bytes()
        if hashlib.sha256(raw).hexdigest()!=old["sha256"]["references.json"]:
            raise ValueError("Historical reference hash mismatch")
        if any(old["sha256"][n]!=manifest["sha256"][n] for n in ("tasks.json","cases.json")):
            raise ValueError("Tasks or cases changed")
        baseline=json.loads(raw)
        if baseline.keys()!=refs.keys() or any(baseline[k]["python"]!=refs[k]["python"] for k in refs):
            raise ValueError("Python references or task IDs changed")
        baselines[version]=baseline
    result={"baseline":"dev-0.18","previous":"dev-0.35","current":manifest["version"],
            "tokenizer_version":tiktoken.__version__,"unchanged_tasks_cases_python":True,
            "changed_evo_tasks":[k for k in refs if refs[k]["evo"]!=baselines["0.18"][k]["evo"]],
            "changed_since_019":[k for k in refs if refs[k]["evo"]!=baselines["0.19"][k]["evo"]],
            "changed_since_024":[k for k in refs if refs[k]["evo"]!=baselines["0.24"][k]["evo"]],"changed_since_027":[k for k in refs if refs[k]["evo"]!=baselines["0.27"][k]["evo"]],"changed_since_028":[k for k in refs if refs[k]["evo"]!=baselines["0.28"][k]["evo"]],"changed_since_029":[k for k in refs if refs[k]["evo"]!=baselines["0.29"][k]["evo"]],"changed_since_030":[k for k in refs if refs[k]["evo"]!=baselines["0.30"][k]["evo"]],"changed_since_031":[k for k in refs if refs[k]["evo"]!=baselines["0.31"][k]["evo"]],"changed_since_032":[k for k in refs if refs[k]["evo"]!=baselines["0.32"][k]["evo"]],"changed_since_033":[k for k in refs if refs[k]["evo"]!=baselines["0.33"][k]["evo"]],"changed_since_034":[k for k in refs if refs[k]["evo"]!=baselines["0.34"][k]["evo"]],"changed_since_035":[k for k in refs if refs[k]["evo"]!=baselines["0.35"][k]["evo"]],"encodings":{}}
    for name in ("o200k_base","cl100k_base"):
        enc=tiktoken.get_encoding(name)
        def count(files):return sum(len(enc.encode_ordinary(s)) for s in files.values())
        rows={k:{"evo_018":count(baselines["0.18"][k]["evo"]),"evo_019":count(baselines["0.19"][k]["evo"]),"evo_024":count(baselines["0.24"][k]["evo"]),"evo_027":count(baselines["0.27"][k]["evo"]),"evo_028":count(baselines["0.28"][k]["evo"]),"evo_029":count(baselines["0.29"][k]["evo"]),"evo_030":count(baselines["0.30"][k]["evo"]),"evo_031":count(baselines["0.31"][k]["evo"]),"evo_032":count(baselines["0.32"][k]["evo"]),"evo_033":count(baselines["0.33"][k]["evo"]),"evo_034":count(baselines["0.34"][k]["evo"]),"evo_035":count(baselines["0.35"][k]["evo"]),"evo_036":count(refs[k]["evo"]),"python":count(refs[k]["python"])} for k in tasks}
        def aggregate(ids):
            return {f:sum(rows[k][f] for k in ids) for f in ("evo_018","evo_019","evo_024","evo_027","evo_028","evo_029","evo_030","evo_031","evo_032","evo_033","evo_034","evo_035","evo_036","python")}
        cats={cat:aggregate([k for k,t in tasks.items() if t["category"]==cat]) for cat in manifest["categories"]}
        result["encodings"][name]={"total":aggregate(list(tasks)),"categories":cats,
            "wins":sum(r["evo_036"]<r["python"] for r in rows.values()),
            "ties":sum(r["evo_036"]==r["python"] for r in rows.values()),
            "losses":sum(r["evo_036"]>r["python"] for r in rows.values()),"tasks":rows}
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path);args=parser.parse_args()
    result=compare()
    if args.out:args.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps({k:{f:v for f,v in r.items() if f!="tasks"} for k,r in result["encodings"].items()},indent=2))

if __name__=="__main__":main()
