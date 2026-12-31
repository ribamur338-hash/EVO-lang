jobs=[["sync",2],["backup",3],["sync",5],["notify",1],["archive",3]]
seen=set()
pending=[]
for job in jobs:
    if job[0] not in seen:
        seen.add(job[0])
        pending.append(job)
pending.sort(key=lambda job:job[1],reverse=True)
print(pending)
print(next((job for job in pending if job[1]>=3),None))
print(sorted(job[0] for job in pending))
