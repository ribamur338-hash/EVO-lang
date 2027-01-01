"""Generate deterministic, separated public corpus files from the authoring set."""
import hashlib
import json
from collections import Counter
from pathlib import Path
from evo_bench.catalog import TASKS

ROOT=Path(__file__).resolve().parent
VERSION="dev-0.18"
def canonical(value):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+"\n").encode("utf-8")
def generate(directory=ROOT):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    prompts=[t for t,_,_ in TASKS]
    assert len({t["id"] for t in prompts})==len(prompts)==100
    outputs={"tasks.json":prompts,"cases.json":{t["id"]:cases for t,cases,_ in TASKS},
             "references.json":{t["id"]:refs for t,_,refs in TASKS}}
    hashes={}
    for name,value in outputs.items():
        raw=canonical(value);(directory/name).write_bytes(raw)
        hashes[name]=hashlib.sha256(raw).hexdigest()
    manifest={"version":VERSION,"split":"public_development","independently_authored":False,
              "tasks":len(prompts),"cases":sum(len(c) for _,c,_ in TASKS),
              "categories":dict(Counter(t["category"] for t in prompts)),
              "sha256":hashes,"languages_with_references":["evo","python"]}
    (directory/"manifest.json").write_bytes(canonical(manifest))
    return manifest
if __name__=="__main__":print(json.dumps(generate(),indent=2))
