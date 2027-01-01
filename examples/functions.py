from functools import reduce
def scale(n=2):return lambda x:x*n
double=scale()
xs=[double(x) for x in [1,2,3,4]]
print(xs)
print(reduce(lambda a,x:a+x,xs,0))
print([xs[i:i+3] for i in range(0,len(xs),3)])
yes,no=[],[]
for x in xs:
    (yes if x>4 else no).append(x)
print([yes,no])
print(min(max(20,0),10))
