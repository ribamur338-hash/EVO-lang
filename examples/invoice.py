def total(price,quantity):
    return price*quantity
items=[{"price":10,"qty":2},{"price":15,"qty":3},{"price":20,"qty":1}]
subtotal=sum(total(i["price"],i["qty"]) for i in items)
discount=10 if subtotal>=80 else 0
print(subtotal)
print(discount)
print(subtotal-discount)
