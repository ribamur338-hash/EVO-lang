"""Rootless Podman backend. Experimental; no fallback to host execution."""
import argparse
import json
import math
import signal
import os
import re
import selectors
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from evo_bench.runner import load_suite,check_files,tail,equal_json,reject_constant,LANGS
from evo_bench.trials import canonical,digest

OUTPUT_LIMIT=64*1024
MAX_REQUEST=1024*1024
METADATA_LIMIT=1024*1024
WALL_SECONDS=15
IMAGE=re.compile(r"sha256:[0-9a-f]{64}\Z")

class IsolationError(RuntimeError):pass

def strict_json(raw):
    """Reject ambiguous duplicate keys, non-finite numbers and non-UTF-8."""
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError("Duplicate JSON key")
            result[key]=value
        return result
    def finite(text):
        value=float(text)
        if not math.isfinite(value):raise ValueError("Non-finite JSON number")
        return value
    return json.loads(raw.decode("utf-8"),object_pairs_hook=pairs,parse_constant=reject_constant,parse_float=finite)

def _metadata(args):
    rc,out,reason=bounded_process(args,b"",limit=METADATA_LIMIT,timeout=10)
    if rc or reason:raise IsolationError("Podman metadata command failed or exceeded limits")
    return strict_json(out)

def preflight(image):
    if type(image) is not str or not IMAGE.fullmatch(image):raise IsolationError("Use exact locally built sha256 image ID")
    if sys.platform!="linux" or os.geteuid()==0:raise IsolationError("Linux non-root evaluator required")
    podman=shutil.which("podman")
    if not podman:raise IsolationError("Rootless Podman unavailable; refusing execution")
    # Podman may auto-mount host paths via mounts.conf. Require an explicit
    # empty rootless override on a dedicated, reviewed evaluator account.
    config=Path(os.environ.get("XDG_CONFIG_HOME",str(Path.home()/".config")))/"containers"/"mounts.conf"
    try:
        with config.open("rb") as f:raw=f.read(65537)
        if len(raw)>65536:raise IsolationError("Rootless mounts.conf exceeds review limit")
        if any(line.strip() and not line.lstrip().startswith("#") for line in raw.decode("utf-8").splitlines()):
            raise IsolationError("Rootless mounts.conf must contain no automatic mounts")
    except (OSError,UnicodeError) as exc:raise IsolationError("Explicit empty rootless mounts.conf required") from exc
    prefix=[podman,"--remote=false"]
    try:
        info=_metadata(prefix+["info","--format","json"])
        host=info["host"]
        if host["security"]["rootless"] is not True or host["cgroupVersion"]!="v2":
            raise IsolationError("Rootless Podman with cgroup v2 required")
        if not {"cpu","memory","pids"}<=set(host.get("cgroupControllers",[])):
            raise IsolationError("Required cgroup controllers unavailable")
        if host["security"].get("seccompEnabled") is not True:
            raise IsolationError("Seccomp must be enabled")
        images=_metadata(prefix+["image","inspect",image])
        if len(images)!=1 or images[0]["Id"]!=image:raise IsolationError("Local image identity mismatch")
    except (OSError,ValueError,KeyError,TypeError,AttributeError,RecursionError,subprocess.SubprocessError) as exc:
        raise IsolationError("Podman preflight failed") from exc
    return prefix

def command(prefix,image,name):
    return prefix+["run","--rm","--name",name,"--pull=never","--network=none",
        "--read-only","--read-only-tmpfs=false","--image-volume=ignore",
        "--tmpfs=/work:rw,noexec,nosuid,nodev,size=8m,mode=1777","--workdir=/work",
        "--user=65532:65532","--cap-drop=ALL","--security-opt=no-new-privileges",
        "--http-proxy=false","--env-host=false","--env=HOME=/work","--ipc=none",
        "--timeout=20","--pids-limit=32","--memory=128m","--memory-swap=128m","--cpus=0.5",
        "--ulimit=nofile=64:64","--ulimit=core=0:0","--log-driver=none",
        "--entrypoint=/usr/local/bin/python","-i",image,"-I","-B","/opt/evo/worker.py"]

def bounded_process(args,payload,*,limit=OUTPUT_LIMIT,timeout=WALL_SECONDS):
    """Bound combined captured bytes and wall time, including blocked stdin."""
    if type(payload) is not bytes or len(payload)>MAX_REQUEST:raise ValueError("Invalid or oversized evaluator payload")
    if type(limit) is not int or not 1<=limit<=METADATA_LIMIT:raise ValueError("Invalid capture limit")
    if type(timeout) not in (int,float) or not math.isfinite(timeout) or not 0<timeout<=60:raise ValueError("Invalid process timeout")
    p=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0,start_new_session=True)
    outputs={"stdout":bytearray(),"stderr":bytearray()}
    start=time.monotonic();pos=0;reason=None
    try:
        with selectors.DefaultSelector() as sel:
            for stream,label in ((p.stdout,"stdout"),(p.stderr,"stderr"),(p.stdin,"stdin")):
                os.set_blocking(stream.fileno(),False)
                sel.register(stream,selectors.EVENT_WRITE if label=="stdin" else selectors.EVENT_READ,label)
            while sel.get_map():
                remaining=timeout-(time.monotonic()-start)
                if remaining<=0:reason="timeout";break
                for key,_ in sel.select(remaining):
                    f=key.fileobj;label=key.data
                    if label=="stdin":
                        try:
                            if pos<len(payload):pos+=os.write(f.fileno(),payload[pos:pos+8192])
                        except BrokenPipeError:pos=len(payload)
                        except BlockingIOError:continue
                        if pos==len(payload):sel.unregister(f);f.close()
                    else:
                        try:data=os.read(f.fileno(),min(8192,limit-sum(map(len,outputs.values()))))
                        except BlockingIOError:continue
                        if not data:sel.unregister(f);f.close();continue
                        outputs[label].extend(data)
                        if sum(map(len,outputs.values()))>=limit:reason="output_limit";break
                if reason:break
        if not reason:
            try:p.wait(timeout=max(0,timeout-(time.monotonic()-start)))
            except subprocess.TimeoutExpired:reason="timeout"
    finally:
        # On timeout/capture failure, kill the dedicated host subprocess
        # group before reaping the leader. Podman container removal is a
        # separate mandatory cleanup in run_case.
        if reason or p.returncode is None:
            try:os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            p.wait()
        for f in (p.stdin,p.stdout,p.stderr):f.close()
    return p.returncode,bytes(outputs["stdout"]),reason

def run_case(prefix,image,language,files):
    name="evo-bench-"+uuid.uuid4().hex
    try:
        return bounded_process(command(prefix,image,name),canonical({"language":language,"files":files}))
    finally:
        # --ignore returns success for an already removed container.
        try:
            cleanup=subprocess.run(prefix+["rm","--force","--ignore",name],timeout=10,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            if cleanup.returncode:raise IsolationError("Container removal failed; stop and inspect evaluator")
        except (OSError,subprocess.SubprocessError) as exc:
            raise IsolationError("Container removal failed; stop and inspect evaluator") from exc

def evaluate(task,cases,language,files,image):
    if language not in ("evo","python"):raise ValueError("Unsupported isolated language")
    if type(files) is not dict:raise ValueError("Candidate must be a JSON object")
    check_files(task,language,files)
    prefix=preflight(image)
    rows=[]
    for case in cases:
        prepared=dict(files);prepared["main"+LANGS[language]]+=tail(language,case["input"])
        start=time.monotonic()
        rc,out,reason=run_case(prefix,image,language,prepared)
        if not reason and rc==125:raise IsolationError("Container runtime failed; no candidate verdict")
        if reason:verdict=reason
        elif rc:verdict="runtime_error"
        else:
            try:verdict="pass" if equal_json(strict_json(out),case["expected"]) else "wrong_output"
            except (ValueError,TypeError,RecursionError):verdict="invalid_json"
        rows.append({"verdict":verdict,"elapsed_ms":round((time.monotonic()-start)*1000)})
    return {"task":task["id"],"language":language,"image":image,"backend":"rootless-podman-experimental",
            "source_sha256":digest(files),"task_sha256":digest(task),"case_set_sha256":digest(cases),"passed":sum(r["verdict"]=="pass" for r in rows),"total":len(rows),"cases":rows}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("task");p.add_argument("language",choices=("evo","python"));p.add_argument("candidate",type=Path)
    p.add_argument("--image",required=True);p.add_argument("--reviewed-isolation",action="store_true");p.add_argument("--smoke-report",type=Path,required=True);p.add_argument("--review-report",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    p.add_argument("--heldout",type=Path,help="Evaluator-owned frozen private directory; keep grades private")
    a=p.parse_args()
    try:
        if not a.reviewed_isolation:raise IsolationError("Evaluator must review external isolation before using it")
        if a.out.exists():raise ValueError("Output already exists")
        from evo_bench.readiness import assess,read_report
        smoke,review=read_report(a.smoke_report),read_report(a.review_report)
        evidence=assess(a.image,smoke,review)
        if not evidence["ready_for_reviewed_pilot"]:raise IsolationError("Readiness evidence missing or invalid; refusing candidate execution")
        if a.heldout:
            from evo_bench.heldout import load
            _,tasks,cases=load(a.heldout)
        else:_,tasks,cases,_=load_suite()
        with a.candidate.open("rb") as f:raw=f.read(MAX_REQUEST+1)
        if len(raw)>MAX_REQUEST:raise ValueError("Candidate JSON exceeds 1 MiB")
        result=evaluate(tasks[a.task],cases[a.task],a.language,strict_json(raw),a.image)
        if a.heldout:result["split"]="private_heldout_caller_supplied_not_independently_verified"
        result["readiness"]={"policy_sha256":evidence["policy_sha256"],"smoke_sha256":digest(smoke),"review_sha256":digest(review)}
        if a.heldout:
            fd=os.open(a.out,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(result,f,indent=2)
        else:
            with a.out.open("x") as f:json.dump(result,f,indent=2)
        print(json.dumps({k:result[k] for k in ("passed","total")}))
        return int(result["passed"]!=result["total"])
    except (IsolationError,ValueError,KeyError,OSError,TypeError,RecursionError) as exc:
        print("EVO isolated: private evaluation refused" if a.heldout else f"EVO isolated: {exc}",file=sys.stderr);return 2

if __name__=="__main__":sys.exit(main())
