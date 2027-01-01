"""Image-only worker. Receives source and a single input, never expected output."""
import json
import os
import sys
from pathlib import Path

def main():
    request=json.loads(sys.stdin.buffer.read(1024*1024+1))
    language=request["language"]
    ext={"evo":".evo","python":".py"}[language]
    files=request["files"]
    name="main"+ext
    if set(files) not in ({name},{name,"helper"+ext}):
        raise ValueError("Invalid source names")
    if any(type(s) is not str for s in files.values()):
        raise ValueError("Source must be text")
    if sum(len(s.encode()) for s in files.values())>256*1024:
        raise ValueError("Source too large")
    os.chdir("/work")
    for filename,source in files.items():
        Path(filename).write_text(source,encoding="utf-8")
    args=[sys.executable,"-B","/opt/evo/evo.py","run",name] if language=="evo" else [sys.executable,"-B",name]
    os.execv(sys.executable,args)

if __name__=="__main__":main()
