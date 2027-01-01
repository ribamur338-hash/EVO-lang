"""Offline gate for caller-supplied external isolation evidence.

No container is launched here. This checks completeness and identity, not
authenticity, independence, actual kernel isolation, or image provenance.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
from pathlib import Path
from evo_bench.isolated import IMAGE,strict_json

ROOT=Path(__file__).resolve().parents[1]
MAX_REPORT=64*1024
# Bind the host-side policy, smoke probe, runtime and image build inputs.
FILES=(
    "evo.py","evo_runtime.py","evo_policy.py","evo_spec.py","evo_lint.py",
    "evo_optimize.py","evo_constrain.py","evo_limits.py","evo_repair.py",
    "evo_stream.py","evo_syntaxfix.py","evo_validate.py","evo_feedback.py",
    "evo_bench/isolated.py","evo_bench/isolation_probe.py",
    "evo_bench/isolation/Containerfile","evo_bench/isolation/worker.py",
    "evo_bench/readiness.py","evo_bench/heldout.py","evo_bench/runner.py","evo_bench/trials.py",
)
SMOKE_CHECKS=frozenset(("nonroot","readonly","no_key","no_interfaces","no_caps",
    "no_new_privs","seccomp","evo_correct","python_correct","wrong_answer","output_cap","wall_cap"))
REVIEW_CHECKS=("dedicated_vm","image_provenance","runtime_config","host_mounts",
               "network_egress","memory_limit","disk_limit","pids_limit",
               "cleanup","no_credentials")

def policy_fingerprint():
    entries={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in FILES}
    data=json.dumps(entries,sort_keys=True,separators=(",",":")).encode()
    return hashlib.sha256(data).hexdigest()

def read_report(path):
    with Path(path).open("rb") as f:raw=f.read(MAX_REPORT+1)
    if len(raw)>MAX_REPORT:raise ValueError("Evidence report exceeds 64 KiB")
    return strict_json(raw)

def text_field(value):
    return type(value) is str and bool(value.strip()) and len(value)<=4096

def template(image):
    if type(image) is not str or not IMAGE.fullmatch(image):raise ValueError("Exact reviewed local image ID required")
    return {"kind":"external_isolation_review_v1","image":image,"policy_sha256":policy_fingerprint(),
            "reviewer":"","checks":{name:{"passed":False,"evidence":""} for name in REVIEW_CHECKS}}

def assess(image=None,smoke=None,review=None):
    fingerprint=policy_fingerprint()
    pinned=type(image) is str and IMAGE.fullmatch(image) is not None
    local=(sys.platform=="linux" and os.geteuid()!=0 and shutil.which("podman") is not None)
    smoke_ok=False;review_ok=False
    if pinned and type(smoke) is dict:
        checks=smoke.get("checks")
        smoke_ok=(smoke.get("kind")=="external_isolation_smoke_not_audit" and smoke.get("image")==image
            and smoke.get("policy_sha256")==fingerprint and smoke.get("passed") is True
            and type(checks) is dict and set(checks)==SMOKE_CHECKS and all(v is True for v in checks.values()))
    if pinned and type(review) is dict:
        checks=review.get("checks")
        review_ok=(review.get("kind")=="external_isolation_review_v1" and review.get("image")==image
            and review.get("policy_sha256")==fingerprint and text_field(review.get("reviewer"))
            and type(checks) is dict and set(checks)==set(REVIEW_CHECKS)
            and all(type(v) is dict and set(v)=={"passed","evidence"} and v["passed"] is True
                    and text_field(v["evidence"]) for v in checks.values()))
    checks={"pinned_image":pinned,"local_rootless_prerequisites":local,
            "matching_passed_smoke_report":smoke_ok,"matching_complete_review_report":review_ok}
    blocked=[name for name,ok in checks.items() if not ok]
    return {"kind":"external_isolation_readiness_not_audit","image":image if pinned else None,
            "policy_sha256":fingerprint,"checks":checks,"blocked":blocked,
            "ready_for_reviewed_pilot":not blocked,
            "note":"Caller-supplied reports checked for completeness and identity only; preflight and independent environment review remain required."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--image");p.add_argument("--smoke-report",type=Path);p.add_argument("--review-report",type=Path)
    p.add_argument("--template",action="store_true");p.add_argument("--out",type=Path)
    a=p.parse_args()
    try:
        if a.template:
            if a.smoke_report or a.review_report:raise ValueError("Template does not accept evidence")
            result=template(a.image)
        else:result=assess(a.image,read_report(a.smoke_report) if a.smoke_report else None,
                           read_report(a.review_report) if a.review_report else None)
        text=json.dumps(result,indent=2)+"\n"
        if a.out:
            with a.out.open("x",encoding="utf-8") as f:f.write(text)
        print(text,end="")
        return 0 if a.template or result["ready_for_reviewed_pilot"] else 2
    except (ValueError,OSError) as exc:
        print(f"EVO readiness: {exc}",file=sys.stderr);return 2

if __name__=="__main__":raise SystemExit(main())
