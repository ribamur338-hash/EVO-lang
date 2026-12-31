def number(s):
    try:
        return int(s)
    except Exception:
        return 0
values=["3","bad","8"]
print([number(x) for x in values])
print(sum(number(x) for x in values))
try:
    raise RuntimeError("invalid input")
except Exception as e:
    print(str(e))
finally:
    print("done")
