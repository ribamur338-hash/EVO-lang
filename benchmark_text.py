"""Measure compact regex and CSV programs against executed references."""
import argparse
import contextlib
import io
import json
import shutil
import subprocess
from pathlib import Path
import evo

ENCODINGS=("o200k_base","cl100k_base")
REGEX_CASES=(
    ("test_digit","test","order 123","[0-9]+",None,True),
    ("test_missing","test","order abc","[0-9]+",None,False),
    ("test_prefix","test","Ana-21","^[A-Z][a-z]+",None,True),
    ("scan_numbers","scan","a12 b34","([0-9]+)",None,["12","34"]),
    ("scan_words","scan","red blue red","[a-z]+",None,["red","blue","red"]),
    ("scan_missing","scan","abc","[0-9]+",None,[]),
    ("replace_numbers","replace","a12 b34","[0-9]+","#","a# b#"),
    ("replace_spaces","replace","a   b  c"," +","_","a_b_c"),
    ("replace_literal","replace","a12","[0-9]+","$1","a$1"),
)
CSV_CASES=(
    ("parse_simple","parse","name,age\nAna,25\nLuis,30\n",",",None,[{"name":"Ana","age":"25"},{"name":"Luis","age":"30"}]),
    ("parse_quoted","parse",'name,note\r\nAna,"hello, world"\r\nLuis,"say ""hi"""\r\n',",",None,[{"name":"Ana","note":"hello, world"},{"name":"Luis","note":'say "hi"'}]),
    ("parse_sep","parse","name;age\nAna;\nLuis;30\n",";",None,[{"name":"Ana","age":""},{"name":"Luis","age":"30"}]),
    ("format_simple","format",[{"name":"Ana","age":"25"},{"name":"Luis","age":"30"}],",",None,"name,age\r\nAna,25\r\nLuis,30\r\n"),
    ("format_quoted","format",[{"name":"Ana","note":"hello, world"},{"name":"Luis","note":'say "hi"'}],",",None,'name,note\r\nAna,"hello, world"\r\nLuis,"say ""hi"""\r\n'),
    ("format_empty","format",[],";",["name","age"],"name;age\r\n"),
)
ALIASES={"test":("s~p","s=~p","rx.test(s,p)","re.test(s,p)","regex.test(s,p)","rx.has(s,p)"),
         "scan":("rx.scan(s,p)","re.scan(s,p)","regex.scan(s,p)","rx.findall(s,p)","rx.matches(s,p)"),
         "replace":("rx.replace(s,p,r)","re.replace(s,p,r)","regex.replace(s,p,r)","rx.sub(s,p,r)"),
         "parse":("csv.parse","parse_csv","table.parse"),
         "format":("csv.stringify","csv.format","csv.dump","table.stringify")}

def compact(data):return json.dumps(data,ensure_ascii=False,separators=(",",":"))
def perl_string(value):return "'"+value.replace("\\","\\\\").replace("'","\\'")+"'"

def regex_sources(case):
    name,op,text,pattern,replacement,expected=case
    setup=f"s={compact(text)}\np={compact(pattern)}\n"+(f"r={compact(replacement)}\n" if replacement is not None else "")
    js_setup=f"const s={compact(text)},p={compact(pattern)}"+(f",r={compact(replacement)}" if replacement is not None else "")+";\n"
    perl_setup=f"my $s={perl_string(text)};my $p={perl_string(pattern)};\n"+(f"my $r={perl_string(replacement)};\n" if replacement is not None else "")
    if op=="test":
        py="re.search(p,s) is not None"
        js="new RegExp(p).test(s)"
        perl="($s=~/$p/?JSON::PP::true:JSON::PP::false)"
    elif op=="scan":
        py="[m.group(0) for m in re.finditer(p,s)]"
        js="s.match(new RegExp(p,'g'))??[]"
        perl_setup+="my @m;push @m,$& while $s=~/$p/g;\n"
        perl="\\@m"
    else:
        py="re.sub(p,lambda m:r,s)"
        js="s.replace(new RegExp(p,'g'),()=>r)"
        perl_setup+="$s=~s/$p/$r/g;\n"
        perl="$s"
    return {"EVO":setup+f"print json.stringify({ALIASES[op][0]})\n",
            "Python":"import re,json\n"+setup+f"print(json.dumps({py}))\n",
            "JavaScript":js_setup+f"console.log(JSON.stringify({js}))\n",
            "Perl":"use JSON::PP;\n"+perl_setup+f"print encode_json({perl});\n"}

def csv_sources(case):
    name,op,data,sep,columns,expected=case
    if op=="parse":
        setup=f"s={compact(data)}\n"
        evo_expr="csv.parse(s"+(","+compact(sep) if sep!="," else "")+")"
        py_expr="list(csv.DictReader(io.StringIO(s,newline='')"+(",delimiter="+compact(sep) if sep!="," else "")+"))"
        pd_expr="p.read_csv(io.StringIO(s),dtype=str,keep_default_na=False"+(",sep="+compact(sep) if sep!="," else "")+").to_dict('records')"
        py="import csv,io,json\n"+setup+f"print(json.dumps({py_expr}))\n"
        pandas="import pandas as p,io,json\n"+setup+f"print(json.dumps({pd_expr}))\n"
    else:
        setup=f"rows={compact(data)}\n"
        if columns is not None:setup+=f"cols={compact(columns)}\n"
        evo_expr="csv.stringify(rows"+(",cols" if columns is not None else "")+(","+compact(sep) if sep!="," else "")+")"
        py="import csv,io,json\n"+setup+"f=io.StringIO(newline='')\n"
        py+="w=csv.DictWriter(f,fieldnames="+("cols" if columns is not None else "list(rows[0])")+(",delimiter="+compact(sep) if sep!="," else "")+")\nw.writeheader()\nw.writerows(rows)\nprint(json.dumps(f.getvalue()))\n"
        pandas="import pandas as p,json\n"+setup+"print(json.dumps(p.DataFrame(rows"+(",columns=cols" if columns is not None else "")+").to_csv(index=False,lineterminator='\\r\\n'"+(",sep="+compact(sep) if sep!="," else "")+")))\n"
    return {"EVO":setup+f"print json.stringify({evo_expr})\n","Python":py,"pandas":pandas}

def execute(language,source,runtimes,pandas_available):
    if language in runtimes:
        binary=runtimes[language]
        if not binary:return None
        return subprocess.run([binary,"-e",source],capture_output=True,text=True,check=True,timeout=10).stdout
    if language=="pandas" and not pandas_available:return None
    with contextlib.redirect_stdout(io.StringIO()) as out:
        if language=="EVO":evo.run(source)
        else:exec(compile(source,"<reference>","exec"),{})
    return out.getvalue()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("evo_text_results.json"))
    args=parser.parse_args()
    import tiktoken
    try:
        import pandas
        pandas_version=pandas.__version__
    except ImportError:pandas_version=None
    encs={n:tiktoken.get_encoding(n) for n in ENCODINGS}
    runtimes={"JavaScript":shutil.which("node"),"Perl":shutil.which("perl")}
    groups={}
    alternatives={op:{a:dict.fromkeys(ENCODINGS,0) for a in names} for op,names in ALIASES.items()}
    for group,cases,builder in (("regex",REGEX_CASES,regex_sources),("csv",CSV_CASES,csv_sources)):
        rows=[]
        for case in cases:
            name,op,*_,expected=case
            row={"case":name,"operation":op,"expected":expected,"languages":{}}
            programs=builder(case)
            for language,source in programs.items():
                output=execute(language,source,runtimes,pandas_version is not None)
                if output is not None and json.loads(output)!=expected:
                    raise AssertionError(f"{name}: {language} produced {output!r}, want {expected!r}")
                row["languages"][language]={"source":source,"validated":output is not None,
                    "tokens":{n:len(enc.encode_ordinary(source)) for n,enc in encs.items()}}
            for alias in ALIASES[op]:
                source=programs["EVO"].replace(ALIASES[op][0],alias,1)
                for n,enc in encs.items():alternatives[op][alias][n]+=len(enc.encode_ordinary(source))
            rows.append(row)
        totals={language:{n:sum(r["languages"][language]["tokens"][n] for r in rows) for n in ENCODINGS} for language in rows[0]["languages"]}
        groups[group]={"cases":rows,"totals":totals}
    report={"description":"Nine regex and six CSV JSON-output programs, including setup/imports. Regex uses a common ASCII pattern subset; replacement is literal. CSV references compare the selected well-formed string-cell domain with matching separators and CRLF output. Alternative spellings are lexical-only. No model-generation, repair or execution speed claims.",
            "tiktoken_version":tiktoken.__version__,"pandas_version":pandas_version,
            "node_version":subprocess.check_output([runtimes["JavaScript"],"--version"],text=True).strip() if runtimes["JavaScript"] else None,
            "perl_version":subprocess.check_output([runtimes["Perl"],"-e","print $^V"],text=True).strip() if runtimes["Perl"] else None,
            "groups":groups,"lexical_candidates":alternatives}
    args.out.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps({"totals":{g:d["totals"] for g,d in groups.items()},"lexical_candidates":alternatives,
        "validated_programs":sum(v["validated"] for d in groups.values() for r in d["cases"] for v in r["languages"].values())},indent=2))

if __name__=="__main__":main()
