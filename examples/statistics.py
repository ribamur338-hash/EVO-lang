values=[12,-3,4,0,9,7]
positive=[x for x in values if x>0]
print(positive)
print(len(positive))
print(sum(positive))
print(sum(x*x for x in values if x>0))
