"""Measure stable ordering, deduplication and search in four actual languages."""
import argparse
import contextlib
import io
import json
import shutil
import subprocess
from pathlib import Path
import evo

ENCODINGS=("o200k_base","cl100k_base")
# Shared-domain fixtures: ASCII strings/integers, integer ordering keys.
# Each expected result is independent of every implementation.
CASES=(
    ("asc_numbers","asc",[3,1,2,1],None,[1,1,2,3]),
    ("asc_rows","asc",[["b",2],["a",1],["c",1],["d",2]],"it[1]",[["a",1],["c",1],["b",2],["d",2]]),
    ("asc_empty","asc",[],None,[]),
    ("desc_numbers","desc",[3,1,2,1],None,[3,2,1,1]),
    ("desc_rows","desc",[["b",2],["a",1],["c",1],["d",2]],"it[1]",[["b",2],["d",2],["a",1],["c",1]]),
    ("desc_empty","desc",[],None,[]),
    ("unique_words","unique",["b","a","b","c","a"],None,["b","a","c"]),
    ("unique_rows","unique",[["b",2],["a",1],["c",1],["d",2]],"it[1]",[["b",2],["a",1]]),
    ("unique_empty","unique",[],None,[]),
    ("find_number","find",[3,1,2],"it>1",3),
    ("find_row","find",[["b",2],["a",1],["c",1]],"it[1]==1",["a",1]),
    ("find_missing","find",[1,2,3],"it>5",None),
)
ALIASES={"asc":("asc","sort","sorted","order","orderBy"),
         "desc":("desc","rsort","reverseSort","sortDesc","descending"),
         "unique":("unique","uniq","distinct","dedup"),
         "find":("find","first","detect","search")}

def sources(case):
    name,op,data,key,expected=case
    literal=json.dumps(data,ensure_ascii=False,separators=(",",":"))
    ex=f"xs.{op}"+(f"({key})" if key else "")
    evo_source=f"xs={literal}\nprint json.stringify({ex})\n"
    py=f"import json\nxs={literal}\n"
    js=f"const xs={literal};\n"
    perl="use JSON::PP;\n"
    if op in ("asc","desc"):
        py_expr="sorted(xs"+(",key=lambda it:"+key if key else "")+(",reverse=True" if op=="desc" else "")+")"
        a,b=("b","a") if op=="desc" else ("a","b")
        js_expr=f"xs.toSorted((a,b)=>{a}"+("[1]" if key else "")+f"-{b}"+("[1]" if key else "")+")"
        perl_expr=f"[sort {{${a}"+("->[1]" if key else "")+f" <=> ${b}"+("->[1]" if key else "")+"} @xs]"
    elif op=="unique":
        if key:
            py+="seen=set()\nv=[]\nfor it in xs:\n    k="+key+"\n    if k not in seen:\n        seen.add(k)\n        v.append(it)\n"
            py_expr="v"
            js+="const seen=new Set();\n"
            js_expr=f"xs.filter(it=>!seen.has({key})&&seen.add({key}))"
            perl+="my %seen;\n"
            perl_expr="[grep {!$seen{$_->[1]}++} @xs]"
        else:
            py_expr="list(dict.fromkeys(xs))"
            js_expr="[...new Set(xs)]"
            perl+="use List::Util qw(uniq);\n"
            perl_expr="[uniq @xs]"
    else:
        py_expr=f"next((it for it in xs if {key}),None)"
        js_expr=f"xs.find(it=>{key})??null"
        perl+="use List::Util qw(first);\n"
        perl_key=key.replace("it[1]","$_->[1]").replace("it","$_")
        perl_expr=f"(first {{{perl_key}}} @xs)"
    perl+="my @xs=("+literal[1:-1]+");\n"
    return {"EVO":evo_source,"Python":py+f"print(json.dumps({py_expr}))\n",
            "JavaScript":js+f"console.log(JSON.stringify({js_expr}))\n",
            "Perl":perl+f"print encode_json({perl_expr});\n"}

def execute(language,source,runtimes):
    if language in runtimes:
        binary=runtimes[language]
        if not binary:return None
        return subprocess.run([binary,"-e",source],capture_output=True,text=True,check=True,timeout=10).stdout
    with contextlib.redirect_stdout(io.StringIO()) as out:
        if language=="EVO":evo.run(source)
        else:exec(compile(source,"<reference>","exec"),{})
    return out.getvalue()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("evo_collections_results.json"))
    args=parser.parse_args()
    import tiktoken
    encs={n:tiktoken.get_encoding(n) for n in ENCODINGS}
    runtimes={"JavaScript":shutil.which("node"),"Perl":shutil.which("perl")}
    rows=[]
    alternatives={op:{a:dict.fromkeys(ENCODINGS,0) for a in names} for op,names in ALIASES.items()}
    for case in CASES:
        name,op,_,_,expected=case
        row={"case":name,"operation":op,"expected":expected,"languages":{}}
        programs=sources(case)
        for language,source in programs.items():
            output=execute(language,source,runtimes)
            if output is not None and json.loads(output)!=expected:
                raise AssertionError(f"{name}: {language} produced {output!r}, want {expected!r}")
            row["languages"][language]={"source":source,"validated":output is not None,
                "tokens":{n:len(enc.encode_ordinary(source)) for n,enc in encs.items()}}
        for alias in ALIASES[op]:
            source=programs["EVO"].replace("."+op,"."+alias,1)
            for n,enc in encs.items():alternatives[op][alias][n]+=len(enc.encode_ordinary(source))
        rows.append(row)
    totals={language:{n:sum(r["languages"][language]["tokens"][n] for r in rows) for n in ENCODINGS} for language in rows[0]["languages"]}
    result={"description":"12 complete JSON-output programs, equivalent within shared scalar/key domains. All imports and literal setup are counted; JSON whitespace is normalized. Perl uniq stringifies values, so the scalar fixtures use homogeneous strings, not mixed types. Noncanonical aliases are lexical only. No model-generation, repair or execution speed claims.",
            "tiktoken_version":tiktoken.__version__,
            "node_version":subprocess.check_output([runtimes["JavaScript"],"--version"],text=True).strip() if runtimes["JavaScript"] else None,
            "perl_version":subprocess.check_output([runtimes["Perl"],"-e","print $^V"],text=True).strip() if runtimes["Perl"] else None,
            "cases":rows,"totals":totals,"lexical_candidates":alternatives}
    args.out.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({"totals":totals,"lexical_candidates":alternatives,
        "validated_programs":sum(r["languages"][l]["validated"] for r in rows for l in totals)},indent=2))

if __name__=="__main__":main()
