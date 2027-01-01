"""Finite-menu constrained decoding over compiler-validated continuations.

Token IDs are standalone suffix encodings, not a general EVO grammar mask.
Clients must use the named tokenizer and exact fixed prefix; stop only at a
terminal node. No model is called and no candidate is executed.
"""
from pathlib import Path
import json
from evo_validate import validate
from evo_optimize import fingerprint,ENCODINGS

MAX_BYTES=128*1024
MAX_SUFFIXES=128
MAX_SUFFIX_BYTES=8192
MAX_TOTAL_SUFFIX_BYTES=65536

def bounded_request(request):
    if not isinstance(request,dict) or not {"prefix","suffixes"}<=set(request)<= {"prefix","suffixes","reference"}:
        raise ValueError("Request keys: prefix, suffixes, optional reference")
    prefix=request["prefix"]
    suffixes=request["suffixes"]
    reference=request.get("reference")
    if type(prefix) is not str or len(prefix.encode("utf-8"))>MAX_BYTES:
        raise ValueError("prefix must be a string of at most 128 KiB")
    if not isinstance(suffixes,list) or not 1<=len(suffixes)<=MAX_SUFFIXES:
        raise ValueError("suffixes must be a list of 1..128 strings")
    if any(type(s) is not str or len(s.encode("utf-8"))>MAX_SUFFIX_BYTES for s in suffixes):
        raise ValueError("each suffix must be a string of at most 8 KiB")
    if sum(len(s.encode("utf-8")) for s in suffixes)>MAX_TOTAL_SUFFIX_BYTES:
        raise ValueError("total suffix bytes exceed 64 KiB")
    if "reference" in request and (type(reference) is not str or len(reference.encode("utf-8"))>MAX_BYTES):
        raise ValueError("reference must be a string of at most 128 KiB")
    return prefix,suffixes,reference

def build(request,*,encoding="o200k_base",data=False,encoder=None):
    if encoding not in ENCODINGS:raise ValueError("Unsupported encoding")
    prefix,suffixes,reference=bounded_request(request)
    if encoder is None:
        try:import tiktoken
        except ImportError as exc:raise ValueError("constrain requires tiktoken (python -m pip install tiktoken)") from exc
        encoder=tiktoken.get_encoding(encoding)
    expected=None
    if reference is not None:
        if not validate(reference,data=data)["ok"]:raise ValueError("Reference must pass selected validation")
        expected=fingerprint(reference)
    # Node: [accepted candidate index or null, {token_id: child_node_index}].
    nodes=[[None,{}]]
    accepted=[];rejected=[];seen=set()
    for i,suffix in enumerate(suffixes):
        if suffix in seen:
            rejected.append({"index":i,"errors":[[None,"C102","Duplicate suffix"]]})
            continue
        seen.add(suffix)
        source=prefix+suffix
        result=validate(source,data=data)
        if not result["ok"]:
            rejected.append({"index":i,"errors":result["errors"]})
            continue
        if expected is not None and fingerprint(source)!=expected:
            rejected.append({"index":i,"errors":[[None,"C101","Generated AST or source metadata differs from reference"]]})
            continue
        ids=encoder.encode_ordinary(suffix)
        if encoder.decode_bytes(ids)!=suffix.encode("utf-8"):
            raise ValueError("Tokenizer round-trip mismatch")
        index=0
        for token in ids:
            edges=nodes[index][1]
            if token not in edges:
                edges[token]=len(nodes);nodes.append([None,{}])
            index=edges[token]
        nodes[index][0]=i
        accepted.append({"index":i,"suffix":suffix,"tokens":ids,
                         "suffix_tokens":len(ids),"whole_source_tokens":len(encoder.encode_ordinary(source))})
    accepted.sort(key=lambda x:(x["suffix_tokens"],x["whole_source_tokens"],x["index"]))
    return {"encoding":encoding,"profile":"data" if data else None,"reference_checked":expected is not None,
            "accepted":accepted,"rejected":rejected,"nodes":nodes}

def mask(report,emitted):
    """Return next allowed IDs and whether stopping is allowed, fail closed."""
    index=0
    for token in emitted:
        if type(token) is not int:return {"allowed":[],"terminal":None,"valid_prefix":False}
        edges=report["nodes"][index][1]
        child=edges.get(token,edges.get(str(token)))
        if child is None:return {"allowed":[],"terminal":None,"valid_prefix":False}
        index=child
    terminal,edges=report["nodes"][index]
    return {"allowed":sorted(int(x) for x in edges),"terminal":terminal,"valid_prefix":True}

def cli(path,encoding,data,emitted=None):
    # Bound JSON itself before decoding (escape-heavy strings are possible).
    with Path(path).open("rb") as f:raw=f.read(2*1024*1024+1)
    if len(raw)>2*1024*1024:raise ValueError("Request JSON exceeds 2 MiB")
    report=build(json.loads(raw),encoding=encoding,data=data)
    result=report if emitted is None else mask(report,emitted)
    print(json.dumps(result,ensure_ascii=False,separators=(",",":")))
    return int(not report["accepted"] or (emitted is not None and not result["valid_prefix"]))
