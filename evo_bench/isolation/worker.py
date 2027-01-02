"""Image-only worker. Receives source and a single input, never expected output."""
import json
import os
import sys
from pathlib import Path

MAX_REQUEST=1024*1024
MAX_SOURCE=256*1024

def parse_request(raw):
    if type(raw) is not bytes or len(raw)>MAX_REQUEST:raise ValueError("Request too large")
    def unique(items):
        result={}
        for k,v in items:
            if k in result:raise ValueError("Duplicate request key")
            result[k]=v
        return result
    request=json.loads(raw.decode("utf-8"),object_pairs_hook=unique)
    if type(request) is not dict or set(request)!={"language","files"}:raise ValueError("Invalid request")
    language=request["language"]
    if type(language) is not str or language not in ("evo","python"):raise ValueError("Invalid language")
    ext={"evo":".evo","python":".py"}[language]
    files=request["files"];name="main"+ext
    if type(files) is not dict or set(files) not in ({name},{name,"helper"+ext}):
        raise ValueError("Invalid source names")
    if any(type(s) is not str for s in files.values()):raise ValueError("Source must be text")
    if sum(len(s.encode("utf-8")) for s in files.values())>MAX_SOURCE:raise ValueError("Source too large")
    return language,name,files

def main():
    language,name,files=parse_request(sys.stdin.buffer.read(MAX_REQUEST+1))
    os.chdir("/work")
    for filename,source in files.items():
        with Path(filename).open("x",encoding="utf-8") as f:f.write(source)
    args=[sys.executable,"-B","/opt/evo/evo.py","run",name] if language=="evo" else [sys.executable,"-B",name]
    os.execv(sys.executable,args)

if __name__=="__main__":main()
