from heapq import heappush,heappop
from itertools import count

g={"start":["a","b"],"a":["end"],"b":["end"]}
q=["start"];parent={"start":None}
for u in q:
    for v in g.get(u,[]):
        if v not in parent:
            parent[v]=u;q.append(v)
print(q)
p=["end"]
while p[-1]!="start":p.append(parent[p[-1]])
print(p[::-1])
d=dict.fromkeys(g,0)
for vs in g.values():
    for v in vs:d[v]=d.get(v,0)+1
q=[v for v in d if d[v]==0]
for u in q:
    for v in g.get(u,[]):
        d[v]-=1
        if d[v]==0:q.append(v)
print(q)
w={"start":[["a",7],["b",2]],"b":[["a",1]],"a":[["end",3]]}
d={"start":0};c=count();q=[(0,next(c),"start")]
while q:
    cost,_,u=heappop(q)
    if cost!=d[u]:continue
    for v,weight in w.get(u,[]):
        new=cost+weight
        if v not in d or new<d[v]:
            d[v]=new;heappush(q,(new,next(c),v))
print(d)
