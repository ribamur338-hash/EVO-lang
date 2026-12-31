"""Measure ordered set algebra, pairing and flattening across executable languages."""
import argparse
import contextlib
import io
import json
import shutil
import subprocess
from pathlib import Path
import evo

ENCODINGS=("o200k_base","cl100k_base")
CASES=(
    ("union_numbers","union",[3,1,1,2],[1,4,3],[3,1,2,4]),
    ("union_text","union",["b","a","b"],["c","a"],["b","a","c"]),
    ("union_empty","union",[],[2,2,1],[2,1]),
    ("inter_numbers","intersection",[3,1,1,2],[1,4,3],[3,1]),
    ("inter_shorter","intersection",[5,4,3,2,1],[1,4],[4,1]),
    ("inter_empty","intersection",[1,2],[],[]),
    ("diff_numbers","difference",[3,1,1,2],[1,4,3],[2]),
    ("diff_text","difference",["c","a","b","a"],["b"],["c","a"]),
    ("diff_empty","difference",[2,2,1],[],[2,1]),
    ("sym_numbers","symmetric",[3,1,1,2],[1,4,3],[2,4]),
    ("sym_text","symmetric",["b","a"],["c","a","c","d"],["b","c","d"]),
    ("sym_empty","symmetric",[],[2,2,1],[2,1]),
    ("zip_equal","zip",[1,2],["a","b"],[[1,"a"],[2,"b"]]),
    ("zip_short","zip",[1,2,3],["a"],[[1,"a"]]),
    ("zip_empty","zip",[],[1,2],[]),
    ("flat_nested","flat",[[1,[2]],3,[]],None,[1,[2],3]),
    ("flat_text","flat",[["a","b"],"cd",["e"]],None,["a","b","cd","e"]),
    ("flat_empty","flat",[],None,[]),
)
ALIASES={
    "union":("a|b","a.union(b)","union(a,b)"),
    "intersection":("a&b","a.intersect(b)","a.intersection(b)","intersect(a,b)"),
    "difference":("a\\b","a-b","a.diff(b)","a.difference(b)"),
    "symmetric":("a^b","a.xor(b)","a.symdiff(b)"),
    "zip":("a.zip(b)","zip(a,b)","a.pair(b)"),
    "flat":("a.flat","a.flatten","flat(a)","flatten(a)"),
}

def compact(data):
    return json.dumps(data,ensure_ascii=False,separators=(",",":"))

def sources(case):
    name,op,a,b,expected=case
    literal=compact(a)
    setup=f"a={literal}\n"+(f"b={compact(b)}\n" if b is not None else "")
    ex=ALIASES[op][0]
    evo_source=setup+f"print json.stringify({ex})\n"
    py="import json\n"+setup
    js=f"const a={literal};\n"+(f"const b={compact(b)};\n" if b is not None else "")
    perl="use JSON::PP;\n"
    perl+=f"my @a=({literal[1:-1]});\n"
    if b is not None:perl+=f"my @b=({compact(b)[1:-1]});\n"
    if op in ("union","intersection","difference","symmetric"):
        perl="use List::Util qw(uniq);\n"+perl
    if op=="union":
        py_expr="list(dict.fromkeys(a+b))"
        js_expr="[...new Set(a).union(new Set(b))]"
        perl_expr="[uniq @a,@b]"
    elif op in ("intersection","difference"):
        positive=op=="intersection"
        py+="s=set(b)\n"
        py_expr="[x for x in dict.fromkeys(a) if x "+("in" if positive else "not in")+" s]"
        if positive:
            # Native JS intersection can reorder by the smaller operand.
            js+="const s=new Set(b);\n"
            js_expr="[...new Set(a)].filter(x=>s.has(x))"
        else:
            js_expr="[...new Set(a).difference(new Set(b))]"
        perl+="my %b=map {$_=>1} @b;\n"
        perl_expr="[grep {"+("" if positive else "!")+"$b{$_}} uniq @a]"
    elif op=="symmetric":
        py+="sa,sb=set(a),set(b)\n"
        py_expr="[x for x in dict.fromkeys(a) if x not in sb]+[x for x in dict.fromkeys(b) if x not in sa]"
        js_expr="[...new Set(a).symmetricDifference(new Set(b))]"
        perl+="my %a=map {$_=>1} @a;\nmy %b=map {$_=>1} @b;\n"
        perl_expr="[(grep {!$b{$_}} uniq(@a)),(grep {!$a{$_}} uniq(@b))]"
    elif op=="zip":
        py_expr="list(zip(a,b))"
        js_expr="a.slice(0,b.length).map((x,i)=>[x,b[i]])"
        perl="use List::Util qw(zip_shortest);\n"+perl
        perl_expr="[zip_shortest(\\@a,\\@b)]"
    else:
        py_expr="[x for row in a for x in (row if isinstance(row,list) else [row])]"
        js_expr="a.flat()"
        perl_expr="[map {ref($_) eq 'ARRAY' ? @$_ : $_} @a]"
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
    parser.add_argument("--out",type=Path,default=Path("evo_sets_results.json"))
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
            source=programs["EVO"].replace("json.stringify("+ALIASES[op][0]+")","json.stringify("+alias+")",1)
            for n,enc in encs.items():alternatives[op][alias][n]+=len(enc.encode_ordinary(source))
        rows.append(row)
    totals={language:{n:sum(r["languages"][language]["tokens"][n] for r in rows) for n in ENCODINGS} for language in rows[0]["languages"]}
    result={"description":"18 complete JSON-output programs with ordered, duplicate-free set algebra, shortest zip and one-level flatten. Inputs are small homogeneous integer or ASCII-string sets (Perl and JavaScript equality can differ on other types). Array/list order is significant; JSON whitespace is ignored. Noncanonical aliases are lexical only; counts include setup and imports. No model-generation, repair or execution speed claims.",
            "tiktoken_version":tiktoken.__version__,
            "node_version":subprocess.check_output([runtimes["JavaScript"],"--version"],text=True).strip() if runtimes["JavaScript"] else None,
            "perl_version":subprocess.check_output([runtimes["Perl"],"-e","print $^V"],text=True).strip() if runtimes["Perl"] else None,
            "cases":rows,"totals":totals,"lexical_candidates":alternatives}
    args.out.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({"totals":totals,"lexical_candidates":alternatives,
        "validated_programs":sum(r["languages"][l]["validated"] for r in rows for l in totals)},indent=2))

if __name__=="__main__":main()
