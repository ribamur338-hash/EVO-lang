"""Experimental local mask transport, adapted from Astra; not EVO syntax."""
import json
from functools import lru_cache

MAX_BITS=16_384
MAX_BYTES=256*1024

@lru_cache(maxsize=1)
def encoders():
    import tiktoken
    return tuple(tiktoken.get_encoding(n) for n in ('o200k_base','cl100k_base'))

def encode(mask):
    from evo_runtime import spans
    bits=[]
    for v in mask:
        if len(bits)>=MAX_BITS:raise ValueError("mask too large")
        if type(v) not in (int,bool) or v not in (0,1):raise ValueError("binary mask required")
        bits.append('1' if v else '0')
    data=''.join(bits)
    alternatives=[]
    for tag,payload in [('i',[i for i,v in enumerate(data) if v=='1']),
                        ('e',[v for pair in spans(data,lambda v:v=='1') for v in pair]),('b',data)]:
        message=json.dumps([tag,len(data),payload],separators=(',',':'))
        if len(message)>MAX_BYTES:continue
        costs=[len(e.encode_ordinary(message)) for e in encoders()]
        alternatives.append((message,costs))
    if not alternatives:raise ValueError("no representation within byte limit")
    return min(alternatives,key=lambda x:(max(x[1]),sum(x[1]),len(x[0]),x[0]))

def decode(message):
    if type(message) is not str or len(message)>MAX_BYTES or not message.isascii():
        raise ValueError("invalid or oversized mask message")
    try:
        envelope=json.loads(message)
    except (ValueError,RecursionError) as exc:
        raise ValueError("invalid mask JSON") from exc
    if type(envelope) is not list or len(envelope)!=3:raise ValueError("invalid mask envelope")
    tag,n,data=envelope
    if type(tag) is not str or type(n) is not int or not 0<=n<=MAX_BITS:raise ValueError("invalid mask header")
    if tag=='b':
        if type(data) is not str or len(data)!=n or any(v not in '01' for v in data):raise ValueError("invalid bits")
        return list(map(int,data))
    if tag not in ('e','i') or type(data) is not list:raise ValueError("invalid positions")
    if len(data)>n+(tag=='e') or (tag=='e' and len(data)%2):raise ValueError("invalid endpoint count")
    previous=-1
    for v in data:
        if type(v) is not int or not previous<v<n+(tag=='e'):raise ValueError("invalid position order or range")
        previous=v
    out=[0]*n
    if tag=='i':
        for v in data:out[v]=1
    else:
        for i in range(0,len(data),2):
            a,b=data[i],data[i+1]
            out[a:b]=[1]*(b-a)
    return out
