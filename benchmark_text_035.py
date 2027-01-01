"""Local 0.34 vs 0.35 optimizer and text microbenchmarks (not model usage)."""
import argparse
import csv
import io
import json
import platform
import tempfile
import warnings
from pathlib import Path
from unittest.mock import patch
import evo
import evo_runtime as rt
import evo_optimize as opt
from evo_optimize import ENCODINGS,MAX_SOURCE,fingerprint,token_counter,compact_line,line_candidates
from benchmark_compiler_031 import paired

def old_optimize(source,*,max_checks=512,counter=None):
    if len(source.encode("utf-8"))>MAX_SOURCE:raise ValueError("Source exceeds 128 KiB optimizer cap")
    if type(max_checks) is not int or not 1<=max_checks<=4096:raise ValueError("max_checks must be in [1,4096]")
    original=fingerprint(source)
    counter=counter or token_counter()
    before=counter(source)
    current=source;score=before;changes=[];checks=0
    def consider(rule,candidate,line):
        nonlocal current,score,checks
        if checks>=max_checks or candidate==current:return False
        checks+=1
        new=counter(candidate)
        if not all(new[k]<=score[k] for k in ENCODINGS) or not any(new[k]<score[k] for k in ENCODINGS):return False
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore",SyntaxWarning)
                if fingerprint(candidate)!=original:return False
        except (evo.EvoSyntax,RecursionError,SyntaxError,ValueError):return False
        changes.append(dict(rule=rule,line=line,tokens_saved={k:score[k]-new[k] for k in ENCODINGS}))
        current,score=candidate,new
        return True
    consider("spacing_all","".join(compact_line(x) for x in current.splitlines(keepends=True)),None)
    # First-improvement local search; work on each line and restart only after
    # an accepted edit. Strict token descent gives a finite search.
    while checks<max_checks:
        changed=False
        for i,line in enumerate(current.splitlines(keepends=True)):
            while checks<max_checks:
                lines=current.splitlines(keepends=True)
                line=lines[i]
                accepted=False
                for rule,proposal in line_candidates(line):
                    if checks>=max_checks:break
                    new="".join(lines[:i]+[proposal]+lines[i+1:])
                    if consider(rule,new,i+1):
                        changed=accepted=True
                        break
                if not accepted:break
            if checks>=max_checks:break
        if not changed:break
    return dict(source=current,before=before,after=score,checks=checks,
                budget_exhausted=checks>=max_checks,changes=changes)

def old_parse(text,sep=","):
    sep=rt._evo_delimiter(sep)
    reader=csv.reader(io.StringIO(text.removeprefix("\ufeff"),newline=""),delimiter=sep,strict=True)
    headers=None;rows=[]
    for values in reader:
        if not values:continue
        if headers is None:headers=rt._evo_columns(values)
        else:
            if len(values)!=len(headers):raise rt.EvoError(f"CSV row ending on line {reader.line_num} has the wrong number of fields")
            rows.append(dict(zip(headers,values)))
    return rows

def old_cell(value):
    kind=type(value)
    if value is None:return ""
    if kind is bool:return "true" if value else "false"
    if kind is str:return value
    if kind is int or (kind is float and rt._evo_isfinite(value)):return str(value)
    raise rt.EvoError("CSV cells must be strings, finite numbers, booleans or null")

def old_stringify(rows):
    columns=list(rows[0]);keys=set(columns)
    buf=io.StringIO(newline="");writer=csv.writer(buf,lineterminator="\r\n")
    writer.writerow(columns)
    for row in rows:
        if set(row)!=keys:raise rt.EvoError("CSV row columns must match the header")
        writer.writerow([old_cell(row[col]) for col in columns])
    return buf.getvalue()

def measure():
    count=token_counter()
    # Many lexical variants of repeated lines, with a fixed attempt budget.
    src="xs = [ 1, 2, 3 ]\n"+"\n".join("print sum ( xs ), len ( xs ), ( 1 + 2 )" for _ in range(24))+"\n"
    def old():return old_optimize(src,counter=count,max_checks=256)
    def new():
        with patch.object(opt,"token_counter",return_value=count):
            return opt.optimize(src,max_checks=256)
    result=old();assert result==new()
    counters={}
    for name,fn in (("baseline",old),("evo",new)):
        with patch.object(evo,"lex",wraps=evo.lex) as lexer:
            assert fn()==result
            counters[name]={"lex_calls":lexer.call_count}
    # Count tokenizer invocations with deterministic built-in-tokenizer seam.
    for name,fn in (("baseline",old_optimize),("evo",opt.optimize)):
        with patch.object(opt,"token_counter",return_value=count),patch(__name__+".token_counter",return_value=count):
            calls=[]
            def tracked(s):calls.append(1);return count(s)
            if name=="baseline":fn(src,counter=tracked,max_checks=256)
            else:
                with patch.object(opt,"token_counter",return_value=tracked):fn(src,max_checks=256)
            counters[name]["tokenizer_calls"]=len(calls)
    text=("item123 abc café 987 xyz\n"*20000)
    pattern="[0-9]+"
    rows=[{"id":str(i),"name":"Ana, café","note":"hello\nworld","state":"ok"} for i in range(40000)]
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"data.csv";path.write_bytes(old_stringify(rows).encode("utf-8"))
        cases={
            "optimizer_25_lines":(old,new),
            "regex_scan_40k_matches":(lambda:[m.group(0) for m in rt._evo_regex_compile(text,pattern).finditer(text)],lambda:rt.rx.scan(text,pattern)),
            "regex_replace_40k_matches":(lambda:rt._evo_regex_compile(text,pattern).sub(lambda m:"X",text),lambda:rt.rx.replace(text,pattern,"X")),
            "csv_read_40k_rows":(lambda:old_parse(path.read_bytes().decode("utf-8")),lambda:rt.csv.read(path)),
            "csv_format_40k_rows":(lambda:old_stringify(rows),lambda:rt.csv.stringify(rows)),
        }
        out={"kind":"local_optimizer_text_microbenchmark_not_model_usage","baseline":"0.34","python":platform.python_version(),"machine":platform.machine(),"repeats":5,"cases":{},
             "optimizer_counts":counters,"optimizer_before":result["before"],"optimizer_after":result["after"],"optimizer_attempts":result["checks"]}
        for name,(a,b) in cases.items():
            assert a()==b(),name
            out["cases"][name]={"equal":True,**paired(a,b,repeats=5)}
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path);a=p.parse_args()
    result=measure()
    if a.out:a.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
