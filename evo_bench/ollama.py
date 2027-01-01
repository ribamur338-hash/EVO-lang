"""Loopback-only Ollama adapter; requires an already installed model."""
import http.client
import json
import re
from evo_bench.model import MAX_RESPONSE

DIGEST=re.compile(r"(?:sha256:)?([a-f0-9]{64})\Z")
MODEL=re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*:[A-Za-z0-9][A-Za-z0-9._-]*\Z")

def normalized(value):
    m=DIGEST.fullmatch(value) if isinstance(value,str) else None
    if not m:raise ValueError("A full model digest is required")
    return m[1]

def settings_for(plan):
    s=plan["settings"]
    if set(s)!={"model_digest","num_ctx"}:raise ValueError("Ollama settings require model_digest and num_ctx")
    normalized(s["model_digest"])
    if type(s["num_ctx"]) is not int or not 2048<=s["num_ctx"]<=131072:raise ValueError("Invalid num_ctx")
    if not MODEL.fullmatch(plan["model"]) or "cloud" in plan["model"].lower():raise ValueError("Use an explicit local model:tag")
    return s

def request_for(plan,prompt):
    s=settings_for(plan)
    return {"model":plan["model"],"prompt":prompt,"stream":False,
            "options":{"num_predict":plan["max_output_tokens"],"num_ctx":s["num_ctx"]}}

def http_json(method,path,data=None):
    # No proxies, redirects, custom URLs, credentials or automatic pulls.
    conn=http.client.HTTPConnection("127.0.0.1",11434,timeout=180)
    try:
        conn.request(method,path,body=json.dumps(data).encode() if data is not None else None,
                     headers={"Content-Type":"application/json"})
        response=conn.getresponse()
        if response.status!=200:raise ValueError("Ollama HTTP request failed")
        raw=response.read(MAX_RESPONSE+1)
        if len(raw)>MAX_RESPONSE:raise ValueError("Ollama response too large")
        result=json.loads(raw)
        if type(result) is not dict:raise ValueError("Invalid Ollama response")
        return result
    finally:conn.close()

def verify_model(plan,transport=http_json):
    settings=settings_for(plan)
    items=[x for x in transport("GET","/api/tags")["models"] if x.get("name")==plan["model"]]
    if len(items)!=1 or normalized(items[0].get("digest"))!=normalized(settings["model_digest"]):
        raise ValueError("Installed model digest mismatch")
    if items[0].get("remote_host") or items[0].get("remote_model"):raise ValueError("Remote model disallowed")

def generate(plan,request,transport=http_json):
    verify_model(plan,transport)
    result=transport("POST","/api/generate",request)
    verify_model(plan,transport)
    if result.get("model")!=plan["model"]:raise ValueError("Returned model mismatch")
    return result
