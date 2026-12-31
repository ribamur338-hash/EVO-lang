import json
from pathlib import Path
data=json.loads(Path("examples/data.json").read_text(encoding="utf-8"))
print(sum(data["scores"]))
print(len(data["scores"]))
print(Path("examples/message.txt").read_text(encoding="utf-8"))
