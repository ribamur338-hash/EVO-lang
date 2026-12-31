"""Token counts and executed array-algebra references: Python, NumPy and JS."""
import argparse
import contextlib
import io
import json
import shutil
import subprocess
from pathlib import Path
import evo

ENCODINGS=("o200k_base","cl100k_base")
# Complete numeric programs; printed Python/EVO scalar/list representations
# are valid JSON for these finite numeric cases, without redundant JSON imports.
CASES=(
    ("dot","matmul",[1,2,3],[4,5,6],"vv",32),
    ("matrix_vector","matmul",[[1,2],[3,4]],[5,6],"mv",[17,39]),
    ("vector_matrix","matmul",[1,2],[[3,4],[5,6]],"vm",[13,16]),
    ("matrix_matrix","matmul",[[1,2],[3,4]],[[2,0],[1,2]],"mm",[[4,4],[10,8]]),
    ("transpose_matrix","transpose",[[1,2,3],[4,5,6]],None,"m",[[1,4],[2,5],[3,6]]),
    ("transpose_vector","transpose",[1,2,3],None,"v",[1,2,3]),
    ("shape_matrix","shape",[[1,2,3],[4,5,6]],None,"m",[2,3]),
    ("shape_vector","shape",[1,2,3],None,"v",[3]),
    ("element_vector","mul",[1,2,3],[4,5,6],"vv",[4,10,18]),
    ("element_matrix","mul",[[1,2],[3,4]],[[2,0],[1,2]],"mm",[[2,0],[3,8]]),
    ("scale_matrix","mul",[[1,2],[3,4]],2,"ms",[[2,4],[6,8]]),
    ("scale_vector","mul",2,[1,2,3],"sv",[2,4,6]),
)
ALIASES={"matmul":("a@b","a.dot(b)","a.matmul(b)","dot(a,b)","a*b","a×b"),
         "transpose":("a.T","a.t","a.transpose","transpose(a)","a'"),
         "shape":("a.shape","a.dim","a.size","shape(a)"),
         "mul":("a.*b","a.mul(b)","mul(a,b)","a*b")}

def compact(data):return json.dumps(data,separators=(",",":"))

def sources(case):
    name,op,a,b,kind,expected=case
    literal=compact(a)
    setup=f"a={literal}\n"+(f"b={compact(b)}\n" if b is not None else "")
    js_setup=f"const a={literal};\n"+(f"const b={compact(b)};\n" if b is not None else "")
    np_setup=f"import numpy as n\na=n.array({literal})\n"+(f"b=n.array({compact(b)})\n" if b is not None else "")
    if op=="matmul":
        py_dot="sum(x*y for x,y in zip("
        dot="const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0);\n"
        py_setup=setup
        if kind=="vv":
            py_expr=py_dot+"a,b))"
            js_expr="dot(a,b)"
        elif kind=="mv":
            py_expr="["+py_dot+"row,b)) for row in a]"
            js_expr="a.map(row=>dot(row,b))"
        else:
            py_setup+="cols=list(zip(*b))\n"
            dot+="const cols=b[0].map((_,i)=>b.map(row=>row[i]));\n"
            if kind=="vm":
                py_expr="["+py_dot+"a,col)) for col in cols]"
                js_expr="cols.map(col=>dot(a,col))"
            else:
                py_expr="[["+py_dot+"row,col)) for col in cols] for row in a]"
                js_expr="a.map(row=>cols.map(col=>dot(row,col)))"
        js_setup+=dot
        setup=py_setup
        np_expr="(a@b).tolist()"
    elif op=="transpose":
        py_expr="[list(x) for x in zip(*a)]" if kind=="m" else "a.copy()"
        js_expr="a[0].map((_,i)=>a.map(row=>row[i]))" if kind=="m" else "a.slice()"
        np_expr="a.T.tolist()"
    elif op=="shape":
        py_expr="[len(a),len(a[0])]" if kind=="m" else "[len(a)]"
        js_expr="[a.length,a[0].length]" if kind=="m" else "[a.length]"
        np_expr="list(a.shape)"
    else:
        if kind=="vv":
            py_expr="[x*y for x,y in zip(a,b)]"
            js_expr="a.map((x,i)=>x*b[i])"
        elif kind=="mm":
            py_expr="[[x*y for x,y in zip(r,s)] for r,s in zip(a,b)]"
            js_expr="a.map((r,i)=>r.map((x,j)=>x*b[i][j]))"
        elif kind=="ms":
            py_expr="[[x*b for x in r] for r in a]"
            js_expr="a.map(r=>r.map(x=>x*b))"
        else:
            py_expr="[a*x for x in b]"
            js_expr="b.map(x=>a*x)"
        np_expr="(a*b).tolist()"
    evo_setup=f"a={literal}\n"+(f"b={compact(b)}\n" if b is not None else "")
    return {"EVO":evo_setup+f"print {ALIASES[op][0]}\n",
            "Python":setup+f"print({py_expr})\n",
            "NumPy":np_setup+f"print({np_expr})\n",
            "JavaScript":js_setup+f"console.log(JSON.stringify({js_expr}))\n"}

def execute(language,source,node,numpy_available):
    if language=="JavaScript":
        if not node:return None
        return subprocess.run([node,"-e",source],capture_output=True,text=True,check=True,timeout=10).stdout
    if language=="NumPy" and not numpy_available:return None
    with contextlib.redirect_stdout(io.StringIO()) as out:
        if language=="EVO":evo.run(source)
        else:exec(compile(source,"<reference>","exec"),{})
    return out.getvalue()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("evo_matrix_results.json"))
    args=parser.parse_args()
    import tiktoken
    try:
        import numpy
        numpy_version=numpy.__version__
    except ImportError:numpy_version=None
    encs={n:tiktoken.get_encoding(n) for n in ENCODINGS}
    node=shutil.which("node")
    rows=[]
    alternatives={op:{a:dict.fromkeys(ENCODINGS,0) for a in names} for op,names in ALIASES.items()}
    for case in CASES:
        name,op,*_,expected=case
        row={"case":name,"operation":op,"expected":expected,"languages":{}}
        programs=sources(case)
        for language,source in programs.items():
            output=execute(language,source,node,numpy_version is not None)
            if output is not None and json.loads(output)!=expected:
                raise AssertionError(f"{name}: {language} produced {output!r}, want {expected!r}")
            row["languages"][language]={"source":source,"validated":output is not None,
                "tokens":{n:len(enc.encode_ordinary(source)) for n,enc in encs.items()}}
        for alias in ALIASES[op]:
            source=programs["EVO"].replace("print "+ALIASES[op][0]+"\n","print "+alias+"\n",1)
            for n,enc in encs.items():alternatives[op][alias][n]+=len(enc.encode_ordinary(source))
        rows.append(row)
    totals={language:{n:sum(r["languages"][language]["tokens"][n] for r in rows) for n in ENCODINGS} for language in rows[0]["languages"]}
    result={"description":"12 complete numeric-output programs, including all setup and imports. Printed finite numeric lists/scalars are JSON-compatible. The common domain is small exact integers, without NumPy broadcasting beyond a scalar; EVO has stricter overflow/shape behavior and exact-rational accumulation for floats. Alternative spellings are lexical-only, including overloaded * and apostrophe candidates. No claim about runtime or model-generation speed.",
            "tiktoken_version":tiktoken.__version__,"numpy_version":numpy_version,
            "node_version":subprocess.check_output([node,"--version"],text=True).strip() if node else None,
            "cases":rows,"totals":totals,"lexical_candidates":alternatives}
    args.out.write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({"totals":totals,"lexical_candidates":alternatives,
        "validated_programs":sum(r["languages"][l]["validated"] for r in rows for l in totals)},indent=2))

if __name__=="__main__":main()
