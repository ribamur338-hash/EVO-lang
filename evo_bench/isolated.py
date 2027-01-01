"""Rootless Podman backend. Experimental; no fallback to host execution."""
import argparse
import json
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
from evo_bench.trials import canonical,digest,read_text

OUTPUT_LIMIT=64*1024
WALL_SECONDS=15
IMAGE=re.compile(r"sha256:[0-9a-f]{64}\Z")

class IsolationError(RuntimeError):pass

def preflight(image):
    if not IMAGE.fullmatch(image):raise IsolationError("Use exact locally built sha256 image ID")
    if sys.platform!="linux" or os.geteuid()==0:raise IsolationError("Linux non-root evaluator required")
    podman=shutil.which("podman")
    if not podman:raise IsolationError("Rootless Podman unavailable; refusing execution")
    # Podman may auto-mount host paths via mounts.conf. Require an explicit
    # empty rootless override on a dedicated, reviewed evaluator account.
    config=Path(os.environ.get("XDG_CONFIG_HOME",str(Path.home()/".config")))/"containers"/"mounts.conf"
    try:
        if any(line.strip() and not line.lstrip().startswith("#") for line in config.read_text().splitlines()):
            raise IsolationError("Rootless mounts.conf must contain no automatic mounts")
    except OSError as exc:raise IsolationError("Explicit empty rootless mounts.conf required") from exc
    prefix=[podman,"--remote=false"]
    try:
        info=json.loads(subprocess.check_output(prefix+["info","--format","json"],timeout=10,stderr=subprocess.DEVNULL))
        host=info["host"]
        if host["security"]["rootless"] is not True or host["cgroupVersion"]!="v2":
            raise IsolationError("Rootless Podman with cgroup v2 required")
        if not {"cpu","memory","pids"}<=set(host.get("cgroupControllers",[])):
            raise IsolationError("Required cgroup controllers unavailable")
        if host["security"].get("seccompEnabled") is not True:
            raise IsolationError("Seccomp must be enabled")
        images=json.loads(subprocess.check_output(prefix+["image","inspect",image],timeout=10,stderr=subprocess.DEVNULL))
        if len(images)!=1 or images[0]["Id"]!=image:raise IsolationError("Local image identity mismatch")
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as exc:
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
    p=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0)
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
                        try:data=os.read(f.fileno(),min(8192,limit+1-sum(map(len,outputs.values()))))
                        except BlockingIOError:continue
                        if not data:sel.unregister(f);f.close();continue
                        outputs[label].extend(data)
                        if sum(map(len,outputs.values()))>limit:reason="output_limit";break
                if reason:break
        if not reason:
            try:p.wait(timeout=max(0,timeout-(time.monotonic()-start)))
            except subprocess.TimeoutExpired:reason="timeout"
    finally:
        if p.poll() is None:p.kill();p.wait()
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
            try:verdict="pass" if equal_json(json.loads(out,parse_constant=reject_constant),case["expected"]) else "wrong_output"
            except (ValueError,TypeError,RecursionError):verdict="invalid_json"
        rows.append({"verdict":verdict,"elapsed_ms":round((time.monotonic()-start)*1000)})
    return {"task":task["id"],"language":language,"image":image,"backend":"rootless-podman-experimental",
            "source_sha256":digest(files),"task_sha256":digest(task),"case_set_sha256":digest(cases),"passed":sum(r["verdict"]=="pass" for r in rows),"total":len(rows),"cases":rows}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("task");p.add_argument("language",choices=("evo","python"));p.add_argument("candidate",type=Path)
    p.add_argument("--image",required=True);p.add_argument("--reviewed-isolation",action="store_true");p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    try:
        if not a.reviewed_isolation:raise IsolationError("Evaluator must review external isolation before using it")
        if a.out.exists():raise ValueError("Output already exists")
        _,tasks,cases,_=load_suite()
        result=evaluate(tasks[a.task],cases[a.task],a.language,json.loads(read_text(a.candidate)),a.image)
        with a.out.open("x") as f:json.dump(result,f,indent=2)
        print(json.dumps({k:result[k] for k in ("passed","total")}))
        return int(result["passed"]!=result["total"])
    except (IsolationError,ValueError,KeyError,OSError) as exc:
        print(f"EVO isolated: {exc}",file=sys.stderr);return 2

if __name__=="__main__":sys.exit(main())
