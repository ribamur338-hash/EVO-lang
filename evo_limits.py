"""Linux process/resource limits for TRUSTED data-profile source, not a sandbox."""
import math
import os
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

MAX_SOURCE=256*1024
ROOT=Path(__file__).resolve().parent

def execute(source,*,mode="run",wall=3.0,cpu=2,memory=128,output=65536):
    """Run compilation and execution in a fresh, resource-limited worker.

    Output is capped separately for stdout and stderr. Reaching the cap is
    conservatively a failure, even if the program happened to finish there.
    """
    if not sys.platform.startswith("linux"):
        raise ValueError("Limited execution requires Linux; no unrestricted fallback.")
    if mode not in ("run","test"):raise ValueError("Invalid execution mode")
    if type(wall) not in (int,float) or not math.isfinite(wall) or not 0<wall<=60:raise ValueError("Wall seconds must be in (0,60]")
    for name,value,lo,hi in (("CPU seconds",cpu,1,60),("Memory MiB",memory,32,2048),("Output bytes",output,128,1048576)):
        if type(value) is not int or not lo<=value<=hi:raise ValueError(f"{name} must be in [{lo},{hi}]")
    if type(source) is not str:raise ValueError("Source must be text")
    raw=source.encode("utf-8")
    if len(raw)>MAX_SOURCE:raise ValueError("Source exceeds 256 KiB")
    with tempfile.TemporaryDirectory(prefix="evo-limit-") as directory:
        with tempfile.TemporaryFile(dir=directory) as out,tempfile.TemporaryFile(dir=directory) as err:
            cmd=[sys.executable,"-I","-S","-B",str(Path(__file__).resolve()),mode,str(cpu),str(memory),str(output)]
            p=subprocess.Popen(cmd,cwd=directory,env={"LANG":"C.UTF-8"},stdin=subprocess.PIPE,stdout=out,stderr=err,start_new_session=True)
            timed=False
            try:p.communicate(raw,timeout=wall)
            except subprocess.TimeoutExpired:
                timed=True
                try:os.killpg(p.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                p.communicate()
            finally:
                if p.poll() is None:
                    try:os.killpg(p.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    p.wait()
            out.seek(0);err.seek(0)
            a,b=out.read(output),err.read(output)
    if timed:status="wall_limit"
    elif len(a)>=output or len(b)>=output or p.returncode==-signal.SIGXFSZ:status="output_limit"
    elif p.returncode==-signal.SIGXCPU:status="cpu_limit"
    elif p.returncode==70:status="memory_error"
    elif p.returncode==71:status="worker_error"
    elif p.returncode<0:status="signal"
    elif p.returncode:status="error"
    else:status="ok"
    return dict(status=status,exit_code=p.returncode,stdout=a.decode("utf-8",errors="replace"),stderr=b.decode("utf-8",errors="replace"))

def worker():
    import resource
    mode,cpu,memory,output=sys.argv[1:]
    try:
        # Apply before parsing or importing any compiler/runtime modules.
        resource.setrlimit(resource.RLIMIT_CPU,(int(cpu),int(cpu)+1))
        cap=int(memory)*1024*1024
        resource.setrlimit(resource.RLIMIT_AS,(cap,cap))
        resource.setrlimit(resource.RLIMIT_FSIZE,(int(output),int(output)))
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        sys.path.insert(0,str(ROOT))
        import evo
    except Exception as exc:
        print(f"Worker setup: {exc}",file=sys.stderr)
        return 71
    try:
        raw=sys.stdin.buffer.read(MAX_SOURCE+1)
        if len(raw)>MAX_SOURCE:raise ValueError("Source exceeds 256 KiB")
        source=raw.decode("utf-8")
        if mode=="test":return evo.run_tests(source,"<EVO>",profile="data")
        evo.run(source,"<EVO>",profile="data")
        return 0
    except MemoryError:
        print("EVO: memory allocation failed",file=sys.stderr)
        return 70
    except Exception as exc:
        line=getattr(exc,"_evo_source_line",None)
        prefix=f"Line {line}: " if line is not None and not str(exc).startswith(f"Line {line}:") else ""
        print(f"EVO: {prefix}{exc}",file=sys.stderr)
        return 1

if __name__=="__main__":sys.exit(worker())
