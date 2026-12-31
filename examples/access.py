teams=[["ana","luis"],["maria","ana"]]
paid=["ana","maria","eva"]
blocked=["maria"]
members=[x for team in teams for x in team]
eligible=[x for x in dict.fromkeys(members) if x in paid and x not in blocked]
print(eligible)
print([list(pair) for pair in zip(eligible,[1,2])])
print(list(dict.fromkeys(members+paid)))
