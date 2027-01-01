"""Measure recovery and named-test programs using real runtimes and tokenizers."""
import argparse
import contextlib
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path
import evo

ENCODINGS=("o200k_base","cl100k_base")
RECOVERY_CASES=(
    ("bad_json","recover","bad",[],[]),
    ("good_json","recover","[1,2]",[],[1,2]),
    ("null_json","recover","null",7,None),
    ("bad_number","recover","not-json",0,0),
    ("catch_error","catch","bad",None,["caught","done"]),
    ("catch_success","catch","[1,2]",None,["ok","done"]),
)
TEST_CASES=(
    ("arithmetic","assert","2+2==4",True),
    ("collection","assert","[1,2].len==2",True),
    ("failed_check","assert","2+2==5",False),
    ("throws_error","throws",'json.parse("bad")',True),
    ("throws_missing","throws",'json.parse("1")',False),
)
# All alternative spellings are lexical-only experiments.
ALIASES={"recover":("!?","??"," rescue "),"catch":("catch","except","recover"),
         "assert":("assert","check","expect"),"throws":("throws","fails","raises"),"test":("test","case")}

def compact(value):return json.dumps(value,ensure_ascii=False,separators=(",",":"))
def perl_string(value):return "'"+value.replace("\\","\\\\").replace("'","\\'")+"'"

def recovery_sources(case):
    name,op,text,fallback,expected=case
    literal=compact(text)
    if op=="recover":
        e=f"s={literal}\nprint json.stringify(json.parse(s)!?{compact(fallback)})\n"
        py=f"import json\ns={literal}\ntry:\n    x=json.loads(s)\nexcept Exception:\n    x={compact(fallback)}\nprint(json.dumps(x))\n"
        js=f"const s={literal};let x;\ntry{{x=JSON.parse(s)}}catch{{x={compact(fallback)}}}\nconsole.log(JSON.stringify(x))\n"
        fallback_perl="[]" if fallback==[] else str(fallback)
        perl=f"use JSON::PP;\nmy $s={perl_string(text)};my $x=eval{{decode_json($s)}};\n$x={fallback_perl} if $@;\nprint encode_json($x);\n"
    else:
        e=f"s={literal}\nevents=[]\ntry:\n    json.parse(s)\n    events.append(\"ok\")\ncatch:\n    events.append(\"caught\")\nfinally:\n    events.append(\"done\")\nprint json.stringify(events)\n"
        py=f"import json\ns={literal}\nevents=[]\ntry:\n    json.loads(s)\n    events.append(\"ok\")\nexcept Exception:\n    events.append(\"caught\")\nfinally:\n    events.append(\"done\")\nprint(json.dumps(events))\n"
        js=f"const s={literal},events=[];\ntry{{JSON.parse(s);events.push('ok')}}catch{{events.push('caught')}}finally{{events.push('done')}}\nconsole.log(JSON.stringify(events))\n"
        perl=f"use JSON::PP;\nmy $s={perl_string(text)};my @events;\neval{{decode_json($s);push @events,'ok'}};\npush @events,'caught' if $@;\npush @events,'done';\nprint encode_json(\\@events);\n"
    return {"EVO":e,"Python":py,"JavaScript":js,"Perl":perl}

def test_sources(case):
    name,op,expr,expected=case
    e=f"test {name}:\n    {op} {expr}\n"
    if op=="assert":
        py_expr=expr.replace("[1,2].len","len([1,2])")
        js_expr=expr.replace("[1,2].len","[1,2].length").replace("==","===")
        perl_expr=expr.replace("[1,2].len","scalar(1,2)") if name!="collection" else "scalar(@{[1,2]})==2"
        py_import="import unittest\n";py_body=f"self.assertTrue({py_expr})"
        js_body=f"assert.ok({js_expr})"
        perl_import="use Test::More tests=>1;\n";perl_body=f"ok({perl_expr},'{name}');\n"
    else:
        value=expr[11:-1]
        py_import="import unittest,json\n";py_body=f"with self.assertRaises(Exception):\n            json.loads({value})"
        js_body=f"assert.throws(()=>JSON.parse({value}))"
        perl_import="use Test::More tests=>1;\nuse JSON::PP;\n"
        perl_body=f"eval{{decode_json({value})}};ok(length($@)>0,'{name}');\n"
    py=py_import+f"class T(unittest.TestCase):\n    def test_{name}(self):\n        {py_body}\nunittest.main(verbosity=2)\n"
    js=f"const test=require('node:test'),assert=require('node:assert/strict');\ntest('{name}',()=>{js_body});\n"
    return {"EVO":e,"Python":py,"JavaScript":js,"Perl":perl_import+perl_body}

def execute(language,source,runtimes,testing):
    if language=="EVO":
        with contextlib.redirect_stdout(io.StringIO()) as out:
            result=evo.run_tests(source) if testing else evo.run(source)
        return (result or 0,out.getvalue())
    binary=runtimes[language]
    if not binary:return None
    proc=subprocess.run([binary,"-c" if language=="Python" else "-e",source],capture_output=True,text=True,timeout=10)
    return proc.returncode,proc.stdout+proc.stderr if testing else proc.stdout

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("evo_reliability_results.json"))
    args=parser.parse_args()
    import tiktoken
    encs={n:tiktoken.get_encoding(n) for n in ENCODINGS}
    runtimes={"Python":sys.executable,"JavaScript":shutil.which("node"),"Perl":shutil.which("perl")}
    groups={}
    alternatives={op:{a:dict.fromkeys(ENCODINGS,0) for a in names} for op,names in ALIASES.items()}
    for group,cases,builder in (("recovery",RECOVERY_CASES,recovery_sources),("tests",TEST_CASES,test_sources)):
        rows=[]
        testing=group=="tests"
        for case in cases:
            name,op,*_,expected=case
            row={"case":name,"operation":op,"expected":expected,"languages":{}}
            programs=builder(case)
            for language,source in programs.items():
                execution=execute(language,source,runtimes,testing)
                if execution is not None:
                    status,output=execution
                    if testing:
                        # Verify the named case actually ran, and expected verdict.
                        correct=(status==0)==expected and name in output
                    else:
                        correct=status==0 and json.loads(output)==expected
                    if not correct:raise AssertionError(f"{name}: {language} {execution!r}, want {expected!r}")
                row["languages"][language]={"source":source,"validated":execution is not None,
                    "tokens":{n:len(enc.encode_ordinary(source)) for n,enc in encs.items()}}
                if execution is not None:row["languages"][language]["exit_status"]=execution[0]
            for operation in (op,"test") if testing else (op,):
                for alias in ALIASES[operation]:
                    source=programs["EVO"].replace(ALIASES[operation][0],alias,1)
                    for n,enc in encs.items():alternatives[operation][alias][n]+=len(enc.encode_ordinary(source))
            rows.append(row)
        totals={language:{n:sum(r["languages"][language]["tokens"][n] for r in rows) for n in ENCODINGS} for language in rows[0]["languages"]}
        groups[group]={"cases":rows,"totals":totals}
    report={"description":"Six JSON recovery programs and five named test cases, including expected failures. Test cases compare expected exit verdict and named-case execution, not exact reporter formatting. Standard-library runners used; no model-generation or repair-token measurements. Alternate spellings lexical only; ?? conflicts with null-coalescing conventions.",
            "tiktoken_version":tiktoken.__version__,"groups":groups,"lexical_candidates":alternatives}
    args.out.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps({"totals":{g:d["totals"] for g,d in groups.items()},"lexical_candidates":alternatives,
        "validated_programs":sum(v["validated"] for d in groups.values() for r in d["cases"] for v in r["languages"].values())},indent=2))

if __name__=="__main__":main()
