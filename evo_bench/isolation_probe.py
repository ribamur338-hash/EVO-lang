"""Reviewed-evaluator acceptance smoke tests; not a security certification."""
import argparse
import json
from pathlib import Path
from evo_bench.isolated import preflight,run_case,IsolationError
from evo_bench.runner import load_suite
from evo_bench.isolated import evaluate,strict_json
from evo_bench.readiness import policy_fingerprint

PROBE="""import os,json,socket
try:
    with open('/opt/evo/probe_write','w') as f:f.write('test')
    readonly=False
except OSError:readonly=True
status=dict(line.split(':',1) for line in open('/proc/self/status') if ':' in line)
print(json.dumps({'nonroot':os.getuid()!=0,'readonly':readonly,
    'no_key':not any(k in os.environ for k in ('OPENAI_API_KEY','ANTHROPIC_API_KEY','AWS_SECRET_ACCESS_KEY')),
    'no_interfaces':all(n=='lo' for _,n in socket.if_nameindex()),
    'no_caps':int(status['CapEff'].strip(),16)==0,
    'no_new_privs':status['NoNewPrivs'].strip()=='1',
    'seccomp':status['Seccomp'].strip()=='2'}))
"""

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--image",required=True);p.add_argument("--reviewed-isolation",action="store_true");p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if not a.reviewed_isolation or a.out.exists():p.error("Explicit review required and output must not exist")
    fingerprint=policy_fingerprint()
    prefix=preflight(a.image)
    rc,out,reason=run_case(prefix,a.image,"python",{"main.py":PROBE})
    if rc or reason:raise IsolationError("Trusted probe failed")
    checks=strict_json(out)
    expected={"nonroot","readonly","no_key","no_interfaces","no_caps","no_new_privs","seccomp"}
    if set(checks)!=expected or not all(v is True for v in checks.values()):raise IsolationError("Isolation smoke check failed")
    _,tasks,cases,refs=load_suite()
    for lang in ("evo","python"):
        r=evaluate(tasks["size"],cases["size"],lang,refs["size"][lang],a.image)
        checks[lang+"_correct"]=r["passed"]==r["total"]
    checks["wrong_answer"]=evaluate(tasks["size"],cases["size"],"python",{"main.py":"def solve(x):return -1"},a.image)["passed"]==0
    checks["output_cap"]=run_case(prefix,a.image,"python",{"main.py":"print('x'*100000)"})[2]=="output_limit"
    checks["wall_cap"]=run_case(prefix,a.image,"python",{"main.py":"while True: pass"})[2]=="timeout"
    if policy_fingerprint()!=fingerprint:raise IsolationError("Evaluator sources changed during probe")
    result={"kind":"external_isolation_smoke_not_audit","image":a.image,"policy_sha256":fingerprint,"checks":checks,"passed":all(checks.values())}
    with a.out.open("x") as f:json.dump(result,f,indent=2)
    print(json.dumps(result,indent=2));return int(not result["passed"])
if __name__=="__main__":raise SystemExit(main())
