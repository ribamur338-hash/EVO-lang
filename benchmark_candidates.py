"""Compare complete JSON-output programs and lexical-only syntax alternatives."""
import argparse
import contextlib
import io
import json
import shutil
import subprocess
from pathlib import Path

import evo

ENCODINGS = ("o200k_base", "cl100k_base")
# Keys in cross-language group examples are strings (Object.groupBy coerces keys).
CASES = (
    ("words", "group", 'words=["apple","pear","ant"]', "words", "it[0]", "it[0]", "it[0]", {"a": ["apple", "ant"], "p": ["pear"]}),
    ("parity", "group", "values=[1,2,3,4]", "values", 'str(it%2)', 'str(it%2)', 'String(it%2)', {"1": [1, 3], "0": [2, 4]}),
    ("teams", "group", 'records=[{"team":"red"},{"team":"blue"},{"team":"red"}]', "records", 'it["team"]', 'it["team"]', 'it.team', {"red": [{"team": "red"}, {"team": "red"}], "blue": [{"team": "blue"}]}),
    ("some_numbers", "any", "xs=[1,2,3]", "xs", "it>2", "it>2", "it>2", True),
    ("some_prices", "any", "prices=[8,12,15]", "prices", "it<10", "it<10", "it<10", True),
    ("some_rows", "any", 'rows=[{"ok":1},{"ok":0}]', "rows", 'it["ok"]', 'it["ok"]', "it.ok", True),
    ("all_numbers", "all", "xs=[1,2,3]", "xs", "it>2", "it>2", "it>2", False),
    ("all_prices", "all", "prices=[8,12,15]", "prices", "it>0", "it>0", "it>0", True),
    ("all_rows", "all", 'rows=[{"ok":1},{"ok":0}]', "rows", 'it["ok"]', 'it["ok"]', "it.ok", False),
)
CANDIDATES = {"group": ("group", "by", "groupBy", "group_by"),
              "any": ("any", "some", "exists"), "all": ("all", "every")}

def programs(case):
    name, op, data, xs, ex, py, js, expected = case
    evo_source = f"{data}\nprint json.stringify({xs}.{op}({ex}))\n"
    if op == "group":
        python_source = f"import json\n{data}\ng={{}}\nfor it in {xs}:\n    g.setdefault({py},[]).append(it)\nprint(json.dumps(g))\n"
        javascript_source = f"const {data};\nconsole.log(JSON.stringify(Object.groupBy({xs},it=>{js})))\n"
    else:
        python_source = f"import json\n{data}\nprint(json.dumps({op}({py} for it in {xs})))\n"
        method = {"any": "some", "all": "every"}[op]
        javascript_source = f"const {data};\nconsole.log(JSON.stringify({xs}.{method}(it=>{js})))\n"
    return {"EVO": evo_source, "Python": python_source, "JavaScript": javascript_source}

def run(language, source, node):
    if language == "JavaScript":
        if not node:
            return None
        return subprocess.run([node, "-e", source], capture_output=True, text=True, check=True, timeout=10).stdout
    with contextlib.redirect_stdout(io.StringIO()) as output:
        if language == "EVO":
            evo.run(source)
        else:
            exec(compile(source, "<reference>", "exec"), {})
    return output.getvalue()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("evo_candidate_results.json"))
    args = parser.parse_args()
    import tiktoken
    encs = {n: tiktoken.get_encoding(n) for n in ENCODINGS}
    node = shutil.which("node")
    rows = []
    alternatives = {op: {candidate: dict.fromkeys(ENCODINGS, 0) for candidate in names} for op,names in CANDIDATES.items()}
    for case in CASES:
        name, op, data, xs, ex, py, js, expected = case
        sources = programs(case)
        row = {"case": name, "operation": op, "expected": expected, "languages": {}}
        for language, source in sources.items():
            output = run(language, source, node)
            if output is not None and json.loads(output) != expected:
                raise AssertionError(f"{name}: {language} produced {output!r}, expected {expected!r}")
            row["languages"][language] = {
                "source": source, "validated": output is not None,
                "tokens": {n: len(enc.encode_ordinary(source)) for n, enc in encs.items()}
            }
        for alt in CANDIDATES[op]:
            source = sources["EVO"].replace(f".{op}(", f".{alt}(", 1)
            for n, enc in encs.items():
                alternatives[op][alt][n] += len(enc.encode_ordinary(source))
        rows.append(row)
    totals = {language: {n: sum(r["languages"][language]["tokens"][n] for r in rows) for n in ENCODINGS} for language in ("EVO", "Python", "JavaScript")}
    report = {
        "description": "Nine complete programs with a JSON-output contract; counts exclude assistant prompts, repair tokens and runtime. JSON whitespace and object key ordering are normalized. Noncanonical EVO aliases are lexical-only, NOT executable. JavaScript grouping comparison covers string keys only.",
        "tiktoken_version": tiktoken.__version__,
        "node_version": subprocess.check_output([node, "--version"], text=True).strip() if node else None,
        "cases": rows, "totals": totals, "lexical_candidates": alternatives
    }
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"totals": totals, "lexical_candidates": alternatives, "validated_programs": sum(r["languages"][l]["validated"] for r in rows for l in totals)}, indent=2))

if __name__ == "__main__":
    main()
