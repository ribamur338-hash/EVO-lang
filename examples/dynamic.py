from math import comb,perm
from bisect import bisect_left
print(comb(10,3),perm(5,2))
tails=[]
for v in [3,1,2,5,4]:
    i=bisect_left(tails,v)
    if i==len(tails):tails.append(v)
    else:tails[i]=v
print(len(tails))
def lcs(a,b):
    r=[0]*(len(b)+1)
    for u in a:
        d=0
        for j,v in enumerate(b,1):
            t=r[j];r[j]=d+1 if u==v else max(r[j-1],t);d=t
    return r[-1]
def edit(a,b):
    r=list(range(len(b)+1))
    for i,u in enumerate(a,1):
        d=r[0];r[0]=i
        for j,v in enumerate(b,1):
            t=r[j];r[j]=min(d+(u!=v),t+1,r[j-1]+1);d=t
    return r[-1]
print(lcs("AGGTAB","GXTXAYB"),edit("kitten","sitting"))
bits=1
for v in [3,5,7]:bits|=bits<<v
print(bits>>8&1)
d=[0]*6
for w,v in [[2,3],[3,4],[4,5]]:
    for i in range(5,w-1,-1):d[i]=max(d[i],d[i-w]+v)
print(d[-1])
