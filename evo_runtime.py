"""EVO runtime (Python 3.10+). Local, trusted programs only."""
from pathlib import Path
import json as _json
import math

class EvoError(RuntimeError): pass

def _evo_iter(value):
    if isinstance(value, bool):
        raise EvoError("A boolean is not a range.")
    return range(value) if isinstance(value, int) else iter(value)

def read_text(path): return Path(path).read_text(encoding="utf-8")
def write_text(path, text): Path(path).write_text(text, encoding="utf-8")
def read_json(path): return _json.loads(read_text(path))
def write_json(path, value): write_text(path, _json.dumps(value, ensure_ascii=False))
class _Json:
    read = staticmethod(read_json)
    write = staticmethod(write_json)
    parse = staticmethod(_json.loads)
    stringify = staticmethod(lambda x: _json.dumps(x, ensure_ascii=False))
json = _Json()
def _evo_raise(value): raise EvoError(str(value))
def _evo_text(value):
    if value is None: return "null"
    if value is True: return "true"
    if value is False: return "false"
    return str(value)
def _evo_print(*args): print(*(_evo_text(x) for x in args))
