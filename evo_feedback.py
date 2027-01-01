"""Lossless compact validation packets and shorter human-readable diagnostics."""
import json

# Templates are fixed by the emitted validator codes, not inferred from source.
# Each value: (prefix, suffix, brief prefix, brief suffix).
TEMPLATES={
    "P102":("Name "," is not available in the data profile.","data: unavailable name ",""),
    "P103":("Attribute "," is not permitted in the data profile.","data: forbidden attribute ",""),
    "P104":("Unsupported generated construct: ","","unsupported construct: ",""),
}
FIXED={
    ("P101","Imports are not permitted in the data profile."):("imports","data: imports forbidden"),
    ("P101","Local imports are not permitted in the data profile."):("local","data: local imports forbidden"),
    ("S102","Parser nesting limit exceeded"):("","parser nesting limit exceeded"),
}
REVERSE_FIXED={(code,tag):msg for (code,msg),(tag,_) in FIXED.items()}

def encode(result):
    """Packet v1: [] means OK; errors are [line,code,payload] or fallback row."""
    if type(result["ok"]) is not bool or result["ok"]!=(not result["errors"]):raise ValueError("Inconsistent validation result")
    rows=[]
    for line,code,msg in result["errors"]:
        if (code,msg) in FIXED:
            rows.append([line,code,FIXED[(code,msg)][0]])
        elif code in TEMPLATES:
            prefix,suffix,_,_=TEMPLATES[code]
            if msg.startswith(prefix) and msg.endswith(suffix) and len(msg)>=len(prefix)+len(suffix):
                rows.append([line,code,msg[len(prefix):len(msg)-len(suffix) if suffix else None]])
            else:rows.append([line,code,msg,0])
        else:rows.append([line,code,msg,0] if code in ("P101","S102") else [line,code,msg])
    return rows

def decode(rows):
    if type(rows) is not list:raise ValueError("Packet must be a list")
    errors=[]
    for row in rows:
        if type(row) is not list or len(row) not in (3,4):raise ValueError("Invalid packet row")
        line,code,payload=row[:3]
        if (line is not None and (type(line) is not int or line<1)) or type(code) is not str or type(payload) is not str:
            raise ValueError("Invalid packet fields")
        if len(row)==4:
            if type(row[3]) is not int or row[3]!=0:raise ValueError("Invalid fallback marker")
            msg=payload
        elif (code,payload) in REVERSE_FIXED:msg=REVERSE_FIXED[(code,payload)]
        elif code in TEMPLATES:
            prefix,suffix,_,_=TEMPLATES[code];msg=prefix+payload+suffix
        elif code in ("P101","S102"):raise ValueError("Unknown fixed template")
        else:msg=payload
        errors.append([line,code,msg])
    return {"ok":not errors,"errors":errors}

def format_packet(result):
    return json.dumps(encode(result),ensure_ascii=False,separators=(",",":"))

def format_brief(result):
    rows=encode(result)
    if not rows:return "OK"
    lines=[]
    for row in rows:
        line,code,payload=row[:3]
        if len(row)==4:msg=payload
        elif (code,payload) in REVERSE_FIXED:msg=FIXED[(code,REVERSE_FIXED[(code,payload)])][1]
        elif code in TEMPLATES:
            _,_,prefix,suffix=TEMPLATES[code];msg=prefix+payload+suffix
        else:msg=payload
        lines.append(f"{line if line is not None else '?'} {code}: {msg}")
    return "\n".join(lines)
