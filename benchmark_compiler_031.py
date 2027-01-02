"""Local compiler microbenchmarks against 0.30 control paths.

No provider/model calls. Source and result equality checked before timing.
"""
import argparse
import json
import platform
import gc
import statistics
import time
import tracemalloc
from pathlib import Path
from unittest.mock import patch
import evo
from evo_stream import Stream
from evo_validate import validate

class OriginalStream(Stream):
    def _checkpoint(self,part):
        try:evo.Compiler(self.committed).compile()
        except evo.EvoIncomplete as exc:
            return dict(line=self.line,status="pending",expected=exc.kind,header_line=exc.line,header_indent=exc.indent)
        except (evo.EvoSyntax,RecursionError):
            result=validate(self.committed);self.failed=True
            return dict(line=self.line,status="invalid",errors=result["errors"])
        return dict(line=self.line,status="complete")

def stream(cls,src):
    s=cls(data=True)
    return s.feed(src),s.finish()

def original_execute(src):
    compiler,code=evo._prepare(src,"sample.evo")
    ns={"__name__":"__main__"}
    exec(compile(code,"sample.evo","exec"),ns)
    return ns["x"]

def current_execute(src):
    return evo._execute(src,"sample.evo")[1]["x"]

def paired(old,new,repeats=5):
    functions={"baseline":old,"evo":new}
    elapsed={k:[] for k in functions}
    for i in range(repeats):
        order=("baseline","evo") if i%2==0 else ("evo","baseline")
        for key in order:
            start=time.perf_counter_ns();result=functions[key]()
            elapsed[key].append((time.perf_counter_ns()-start)/1e6);del result
    out={}
    for key,fn in functions.items():
        gc.collect();tracemalloc.start()
        try:
            result=fn();_,peak=tracemalloc.get_traced_memory();del result
        finally:tracemalloc.stop()
        out[key]={"median_ms":statistics.median(elapsed[key]),"peak_traced_bytes":peak}
    return out

def measure():
    # 120 committed lines; varied enough to need real expression parsing.
    stream_src="x=0\n"+"\n".join(f"x+=({i}*2+1)//3" for i in range(119))+"\n"
    execute_src="x=0\n"+"\n".join(f"x+=({i}*2+1)//3" for i in range(399))+"\n"
    cases={
        "stream_120_lines":(lambda:stream(OriginalStream,stream_src),lambda:stream(Stream,stream_src)),
        "ordinary_execute_400_lines":(lambda:original_execute(execute_src),lambda:current_execute(execute_src)),
    }
    out={"kind":"local_compiler_microbenchmark_not_model_usage","python":platform.python_version(),"machine":platform.machine(),
         "repeats":5,"cases":{}}
    for name,(old,new) in cases.items():
        assert old()==new(),name
        out["cases"][name]={"equal":True,**paired(old,new)}
    counts={}
    for name,cls in (("baseline",OriginalStream),("evo",Stream)):
        with patch("evo.lex",wraps=evo.lex) as call:
            stream(cls,stream_src)
            counts[name]=call.call_count
    out["stream_lex_calls_including_final_validation"]=counts
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path);args=p.parse_args()
    result=measure()
    if args.out:args.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
