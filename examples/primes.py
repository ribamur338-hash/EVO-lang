def prime(n):
    if n<2:
        return False
    for i in range(2,n):
        if n%i==0:
            return False
    return True
primes=[]
for n in range(50):
    if prime(n):
        primes.append(n)
print(primes)
