import json
xs=[1,2,3]
xs[0]+=1
xs[-1]*=4
m={"items":xs}
m["items"][1]+=5
m["new"]=9
print(json.dumps(m))
