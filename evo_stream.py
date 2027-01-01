"""Bounded line-commit checkpoints for streaming EVO source.

Recompile the committed prefix using retained lexical records, not a second grammar. An open suite/handler
is pending, not valid; unfinished physical lines are not parsed. Finalize
with the ordinary validator, including the optional data policy. This is
not an incremental AST parser or an unrestricted token mask.
"""
import json
import re
import sys
from pathlib import Path
import evo
from evo_validate import validate

MAX_BYTES=64*1024
MAX_LINES=256

class Stream:
    def __init__(self,*,data=False):
        self.data=data
        self.committed=""
        self._lexed=[]
        self.tail=""
        self.line=0
        self.closed=False
        self.failed=False
        self.bytes=0

    def _checkpoint(self,part):
        try:
            # Previously committed LF/CRLF lines cannot change. Retain their
            # lexical records only; parser and generated-code checks rerun.
            record=evo._lex_source_line(part.removesuffix("\r"),self.line)
            if record:self._lexed.append(record)
            evo.Compiler._from_lexed_lines(self._lexed).compile()
        except evo.EvoIncomplete as exc:
            return dict(line=self.line,status="pending",expected=exc.kind,header_line=exc.line,header_indent=exc.indent)
        except (evo.EvoSyntax,RecursionError):
            result=validate(self.committed)
            self.failed=True
            return dict(line=self.line,status="invalid",errors=result["errors"])
        return dict(line=self.line,status="complete")

    def feed(self,chunk):
        if self.closed or self.failed:raise ValueError("Stream is closed or failed")
        if type(chunk) is not str:raise ValueError("Chunk must be text")
        new_bytes=len(chunk.encode("utf-8"))
        if self.bytes+new_bytes>MAX_BYTES:raise ValueError("Stream exceeds 64 KiB")
        incoming=self.tail+chunk
        # LF and CRLF only; do not silently count other Python splitlines
        # separators as a single committed physical line.
        if re.search(r"\r(?!\n|$)|[\v\f\x1c-\x1e\x85\u2028\u2029]",incoming):
            raise ValueError("Stream requires LF or CRLF line separators")
        parts=incoming.split("\n")
        if self.line+len(parts)-1>MAX_LINES:raise ValueError("Stream exceeds 256 committed lines")
        self.bytes+=new_bytes
        events=[]
        self.tail=parts.pop()
        for part in parts:
            self.committed+=part+"\n"
            self.line+=1
            event=self._checkpoint(part)
            events.append(event)
            if self.failed:
                # The remaining chunk is not accepted. The invalid event is
                # terminal; callers must correct the source and start again.
                self.tail=""
                break
        return events

    def finish(self):
        if self.closed:raise ValueError("Stream is closed")
        self.closed=True
        if self.failed:return dict(status="invalid",line=self.line,errors=validate(self.committed)["errors"],final=True)
        if self.tail.endswith("\r"):raise ValueError("Stream ended with a lone CR; use LF or CRLF")
        if self.tail and self.line>=MAX_LINES:raise ValueError("Stream exceeds 256 lines")
        result=validate(self.committed+self.tail,data=self.data)
        return dict(status="complete" if result["ok"] else "invalid",line=self.line+bool(self.tail),
                    errors=result["errors"],final=True)

def cli(path,data=False):
    if path=="-":raw=sys.stdin.buffer.read(MAX_BYTES+1)
    else:
        with Path(path).open("rb") as f:raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("Stream exceeds 64 KiB")
    stream=Stream(data=data)
    for event in stream.feed(raw.decode("utf-8-sig")):
        print(json.dumps(event,ensure_ascii=False,separators=(",",":")))
    result=stream.finish()
    print(json.dumps(result,ensure_ascii=False,separators=(",",":")))
    return int(result["status"]!="complete")
