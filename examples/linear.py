units=[[2,3,1],[1,0,4]]
prices=[10,20,5]
costs=[sum(x*y for x,y in zip(row,prices)) for row in units]
print(costs)
print([x*2 for x in costs])
print([list(col) for col in zip(*units)])
print([len(units),len(units[0])])
