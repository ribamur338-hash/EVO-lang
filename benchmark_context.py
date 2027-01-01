"""Measure reference-context tokens and regression-test the data profile."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import evo
from evo_spec import manifest

ROOT=Path(__file__).resolve().parent
ENCODINGS=("o200k_base","cl100k_base")
DENIED_EXAMPLES={"codes.evo","files.evo"}
FAULTS={
    "local_import":("import absent","P101"),
    "math_import":("import math","P101"),
    "host_open":('print open("x")',"P102"),
    "host_path":('print Path("x")',"P102"),
    "eval":('print eval("1")',"P102"),
    "globals":("print globals()","P102"),
    "reflection":('print getattr(json,"read")',"P102"),
    "write":('write_text("x","y")',"P102"),
    "json_read":('print json.read("x")',"P103"),
    "csv_write":('csv.write("x",[])',"P103"),
    "aliased_read":('j=json\nprint j.read("x")',"P103"),
    "format":('print "{}".format(1)',"P103"),
}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("evo_context_results.json"))
    args=parser.parse_args()
    import tiktoken
    enc={n:tiktoken.get_encoding(n) for n in ENCODINGS}
    def count(s):return {n:len(e.encode(s)) for n,e in enc.items()}
    materials={p:(ROOT/p).read_text(encoding="utf-8") for p in ("AI_GUIDE.md","AI_QUICK.md","grammar.ebnf")}
    materials["spec_json"]=json.dumps(manifest(),separators=(",",":"))
    tokens={name:count(source) for name,source in materials.items()}
    rows=[]
    for path in sorted((ROOT/"examples").glob("*.evo")):
        src=path.read_text(encoding="utf-8")
        issues=evo.audit_source(src,path.name)
        if path.name in DENIED_EXAMPLES:
            assert issues,path
            rows.append(dict(case=path.name,verdict="denied",issues=issues))
            continue
        assert not issues,(path,issues)
        outputs=[]
        for profile in (None,"data"):
            with contextlib.redirect_stdout(io.StringIO()) as out:evo.run(src,str(path),profile)
            outputs.append(out.getvalue())
        assert outputs[0]==outputs[1],(path,outputs)
        rows.append(dict(case=path.name,verdict="matched",output=outputs[0]))
    faults=[]
    for name,(src,expected) in FAULTS.items():
        issues=evo.audit_source(src,"fault.evo")
        assert expected in {d["code"] for d in issues},(name,issues)
        faults.append(dict(case=name,source=src,expected_code=expected,issues=issues))
    result=dict(context_tokens=tokens,examples=rows,faults=faults,
        matched=sum(r["verdict"]=="matched" for r in rows),denied=sum(r["verdict"]=="denied" for r in rows),
        caveat="Context lengths, not model usage; data profile regression, not a penetration test or sandbox.")
    args.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(tokens,indent=2))
    print(f"{result['matched']} trusted examples matched; {result['denied']} file-using examples and {len(faults)} policy cases denied.")
if __name__=="__main__":main()
