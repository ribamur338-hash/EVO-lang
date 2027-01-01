"""Nonexecuting candidate gate: actual parser, optional data policy, compact JSON."""
import re
import evo

def validate(source,*,data=False):
    """No dependency resolution or execution. Returns line, code, message."""
    try:
        compiler=evo.Compiler(source)
        code=compiler.compile()
    except evo.EvoSyntax as exc:
        message=str(exc)
        match=re.match(r"Line (\d+)(?:, column (\d+))?: (.*)",message,re.S)
        if match:
            line,column,message=match.groups()
            if column:message=f"Column {column}: {message}"
            return {"ok":False,"errors":[[int(line),"S101",message]]}
        return {"ok":False,"errors":[[None,"S101",message]]}
    except RecursionError:
        return {"ok":False,"errors":[[None,"S102","Parser nesting limit exceeded"]]}
    if data:
        from evo_policy import audit
        issues=audit(code,compiler.source_lines,"<candidate>")
        errors=[[d["line"],d["code"],d["message"]] for d in issues]
        return {"ok":not errors,"errors":errors}
    return {"ok":True,"errors":[]}

def format_plain(result):
    """Low-token feedback for humans and language models."""
    return "OK" if result["ok"] else "\n".join(f"{line} {code}: {msg}" for line,code,msg in result["errors"])
