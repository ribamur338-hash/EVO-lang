def price(cost,qty=1):
    if type(cost) not in (int,float) or type(qty) is not int:raise TypeError()
    return cost*qty
def label(name):
    if type(name) is not str:raise TypeError()
    return "Item: "+name
def multiplier(n):
    if type(n) is not int:raise TypeError()
    return lambda x:x*n
print(price(2.5,4))
print(label("tea"))
print(multiplier(3)(5))
try:print(price("bad"))
except TypeError:print(0)
