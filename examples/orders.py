orders=[{"name":"Ada","price":80,"paid":True},{"name":"Lin","price":45,"paid":False},{"name":"Max","price":120,"paid":True}]
print([o["name"] for o in orders if o["paid"]])
print(sum(o["price"] for o in orders if o["paid"]))
print(sum(1 for o in orders if not o["paid"]))
