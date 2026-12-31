import csv,re
with open("examples/codes.csv",encoding="utf-8",newline="") as f:
    rows=list(csv.DictReader(f))
valid=[r for r in rows if re.search("^[A-Z]{2}[0-9]{3}$",r["code"])]
print([r["code"] for r in valid])
print(sum(int(r["qty"]) for r in valid))
print(re.findall("[0-9]+","AB123 CD456"))
