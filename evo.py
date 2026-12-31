"""EVO 0.8 experimental: lexer, parser, Python transpiler and run/check CLI."""
import argparse
import ast
import keyword
import math
import re
import sys
from pathlib import Path

class EvoSyntax(Exception): pass

# Range is deliberately a separate token: 0..10 is not a float.
TOKEN = re.compile(r'''\s+|\#.*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\d+(?:\.(?!\.)\d+)?(?:[eE][+-]?\d+)?|[A-Za-z_][A-Za-z_0-9]*|=>|\.\*|\.\.|\+\+|--|\+=|-=|\*=|/=|==|!=|!\?|<=|>=|\*\*|//|[()\[\]{}.,:;?+*/%<>=!&|~^@\\-]''')
NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9]*\Z")
RESERVED = set("fn print null true false and or not if else elif for in while break continue return raise import it const try catch finally assert throws test".split())
SET_OPS={"|":"union","&":"intersection","^":"symmetric","\\":"difference"}
COMPARISONS = {"in","==","!=","<",">","<=",">=","~"}
OPS = {"!?":7,"or":10,"and":20,"in":30,"~":30,"==":30,"!=":30,"<":30,">":30,"<=":30,">=":30,"|":31,"^":32,"&":33,"\\":33,"..":35,"+":40,"-":40,"*":50,"@":50,".*":50,"/":50,"//":50,"%":50,"**":60}

def lex(text, lineno):
    pos=0; tokens=[]
    while pos<len(text):
        m=TOKEN.match(text,pos)
        if not m: raise EvoSyntax(f"Line {lineno}, column {pos+1}: unrecognized character {text[pos]!r}")
        v=m.group(); pos=m.end()
        if v.startswith("#"): break
        if not v.isspace(): tokens.append(v)
    return tokens

def identifier(s, lineno, *, allow_it=False):
    if s=="it" and allow_it: return s
    if not NAME.fullmatch(s) or s in RESERVED or keyword.iskeyword(s) or s.startswith("_evo_") or s.startswith("__"):
        raise EvoSyntax(f"Line {lineno}: invalid identifier: {s!r}")
    return s

class Expr:
    def __init__(self,tokens,line): self.t=tokens; self.i=0; self.line=line; self.it_depth=0
    def peek(self): return self.t[self.i] if self.i<len(self.t) else ""
    def take(self):
        if not self.peek(): self.err("incomplete expression")
        s=self.peek();self.i+=1;return s
    def accept(self,s):
        if self.peek()==s:self.i+=1;return True
        return False
    def need(self,s):
        if not self.accept(s):self.err(f"expected {s!r}, got {self.peek()!r}")
    def err(self,s): raise EvoSyntax(f"Line {self.line}: {s}")
    def args(self,end=")"):
        a=[]
        if self.accept(end):return a
        while True:
            a.append(self.expr())
            if self.accept(end):return a
            self.need(",")
            if self.accept(end):return a
    def expr(self, minp=0, stop=()):
        tok=self.take()
        if tok in ("-","+","not","!"):
            op="not " if tok in ("not","!") else tok
            lhs=f"({op}{self.expr(25 if tok in ('not','!') else 55,stop)})"
        elif tok=="(":
            lhs=self.expr();self.need(")");lhs=f"({lhs})"
        elif tok=="[":
            lhs="["+ ", ".join(self.args("]")) +"]"
        elif tok=="{":
            entries=[]
            if not self.accept("}"):
                while True:
                    k=self.expr();self.need(":");v=self.expr();entries.append(f"{k}: {v}")
                    if self.accept("}"):break
                    self.need(",")
                    if self.accept("}"):break
            lhs="{"+", ".join(entries)+"}"
        elif tok in ("null","true","false"):lhs={"null":"None","true":"True","false":"False"}[tok]
        elif tok.startswith(('"',"'")):
            try: value=ast.literal_eval(tok)
            except (SyntaxError,ValueError): self.err("invalid string literal")
            lhs=repr(value)
        elif tok[0].isdigit():
            try: value=ast.literal_eval(tok)
            except (ValueError,SyntaxError):self.err("invalid number")
            if isinstance(value,float) and not math.isfinite(value):self.err("floating-point literal out of range")
            lhs=repr(value)
        else: lhs=identifier(tok,self.line,allow_it=self.it_depth>0)
        compared=False
        while True:
            tok=self.peek()
            if not tok or tok in stop:break
            if tok=="(":
                self.take(); lhs=f"{lhs}({', '.join(self.args())})";continue
            if tok=="[":
                self.take()
                a="" if self.peek()==":" else self.expr()
                if self.accept(":"):
                    b="" if self.peek()=="]" else self.expr()
                    self.need("]");lhs=f"{lhs}[{a}:{b}]"
                else:
                    if not a:self.err("empty index")
                    self.need("]");lhs=f"{lhs}[{a}]"
                continue
            if tok==".":
                self.take();name=self.take();identifier(name,self.line)
                if name in ("asc","desc") and self.peek()!="(":
                    lhs=f"_evo_order({lhs}, {name=='desc'})";continue
                if name=="zip":
                    self.need("(");other=self.expr();self.need(")")
                    lhs=f"_evo_zip({lhs}, {other})";continue
                if name in ("T","shape") and self.peek()!="(":
                    helper="_evo_transpose" if name=="T" else "_evo_shape"
                    lhs=f"{helper}({lhs})";continue
                if name in ("len","sum","stats","freq","unique","flat") and self.peek()!="(":
                    helper=name if name in ("len","sum") else "_evo_"+name
                    lhs=f"{helper}({lhs})";continue
                if name in ("map","filter","count","sum","group","any","all","stats","freq","asc","desc","unique","find") and self.accept("("):
                    self.it_depth+=1
                    try:
                        val=self.expr(stop=("if",))
                        pred=None
                        if self.accept("if"):
                            if name not in ("sum","stats","freq"):self.err("the 'if' guard is only supported in sum, stats and freq")
                            pred=self.expr()
                        self.need(")")
                    finally:self.it_depth-=1
                    if name=="map":lhs=f"[{val} for it in {lhs}]"
                    elif name=="filter":lhs=f"[it for it in {lhs} if {val}]"
                    elif name=="count":lhs=f"sum(1 for it in {lhs} if {val})"
                    elif name=="group":lhs=f"_evo_group(({val}, it) for it in {lhs})"
                    elif name in ("any","all"):lhs=f"_evo_{name}({val} for it in {lhs})"
                    elif name in ("asc","desc"):lhs=f"_evo_order((({val}, it) for it in {lhs}), {name=='desc'}, True)"
                    elif name=="unique":lhs=f"_evo_unique((({val}, it) for it in {lhs}), True)"
                    elif name=="find":lhs=f"_evo_find(it for it in {lhs} if {val})"
                    elif name in ("stats","freq"):lhs=f"_evo_{name}({val} for it in {lhs}"+(f" if {pred}" if pred is not None else "")+")"
                    else:lhs=f"sum({val} for it in {lhs}"+(f" if {pred}" if pred is not None else "")+")"
                    continue
                lhs=f"{lhs}.{name}";continue
            if tok=="?" and minp<=5:
                self.take();yes=self.expr();self.need(":");no=self.expr(5,stop);lhs=f"({yes} if {lhs} else {no})";continue
            p=OPS.get(tok,-1)
            if p<minp:break
            if tok in COMPARISONS:
                if compared:self.err("chained comparisons are not supported; use and")
                compared=True
            self.take()
            rhs=self.expr(p if tok in ("**","!?") else p+1,stop)
            if tok=="!?":lhs=f"_evo_recover(lambda: {lhs}, lambda: {rhs})"
            elif tok in SET_OPS:lhs=f"_evo_setop({lhs}, {rhs}, {SET_OPS[tok]!r})"
            elif tok=="~":lhs=f"_evo_regex_test({lhs}, {rhs})"
            elif tok=="@":lhs=f"_evo_matmul({lhs}, {rhs})"
            elif tok==".*":lhs=f"_evo_mul({lhs}, {rhs})"
            elif tok=="..":lhs=f"range({lhs}, {rhs})"
            else:lhs=f"({lhs} {tok} {rhs})"
        return lhs
    def all(self):
        v=self.expr()
        if self.peek():self.err(f"unexpected token {self.peek()!r}")
        return v

def expression(ts,line):return Expr(ts,line).all()

def split_top(tokens, sep):
    depth=0;out=[];start=0
    for i,t in enumerate(tokens):
        if t in ("(","[","{"):depth+=1
        elif t in (")","]","}"):depth-=1
        elif depth==0 and t==sep:out.append(tokens[start:i]);start=i+1
    out.append(tokens[start:]);return out

class Compiler:
    def __init__(self,src):
        self.lines=[];self.out=[];self.source_lines=[];self.tests=[];self.i=0;self.current_line=0
        for num,line in enumerate(src.splitlines(),1):
            prefix=line[:len(line)-len(line.lstrip())]
            if "\t" in prefix:raise EvoSyntax(f"Line {num}: use spaces, not tabs")
            ts=lex(line.lstrip(),num)
            if ts:self.lines.append((len(prefix),num,ts))
    def emit(self,depth,line):
        self.out.append("    "*depth+line)
        self.source_lines.append(self.current_line)
    def suite(self,depth,indent):
        if self.i>=len(self.lines) or self.lines[self.i][0]<=indent:raise EvoSyntax(f"Line {self.current_line}: expected an indented block")
        self.block(depth,self.lines[self.i][0])
    def block(self,depth,indent):
        while self.i<len(self.lines):
            ind,n,t=self.lines[self.i]
            if ind<indent:return
            if ind>indent:raise EvoSyntax(f"Line {n}: unexpected indentation")
            self.i+=1
            self.current_line=n
            head=t[0]
            if head=="fn":
                if len(t)<5 or t[2]!="(":raise EvoSyntax(f"Line {n}: invalid function")
                name=identifier(t[1],n)
                try:j=t.index(")",3)
                except ValueError:raise EvoSyntax(f"Line {n}: missing )")
                params=[] if j==3 else [identifier(x[0],n) if len(x)==1 else self.bad(n,"invalid parameter") for x in split_top(t[3:j],",")]
                if len(set(params))!=len(params):raise EvoSyntax(f"Line {n}: duplicate parameters")
                self.emit(depth,f"def {name}({', '.join(params)}):")
                rest=t[j+1:]
                if rest==[":"]:self.suite(depth+1,indent)
                elif rest and rest[0]=="=>":self.emit(depth+1,"return "+expression(rest[1:],n))
                else:raise EvoSyntax(f"Line {n}: use => expression or : followed by a block")
            elif head in ("if","elif","while","for","else"):
                if t[-1]!=":":raise EvoSyntax(f"Line {n}: missing :")
                if head=="for":
                    if len(t)<5 or t[2]!="in":raise EvoSyntax(f"Line {n}: use for name in expression:")
                    name=identifier(t[1],n);s=f"for {name} in _evo_iter({expression(t[3:-1],n)}):"
                elif head=="else":
                    if t!=["else",":"]:raise EvoSyntax(f"Line {n}: invalid else")
                    s="else:"
                else:s=f"{head} {expression(t[1:-1],n)}:"
                self.emit(depth,s);self.suite(depth+1,indent)
            elif head=="try":
                if t!=["try",":"]:self.bad(n,"use try:")
                self.emit(depth,"try:");self.suite(depth+1,indent)
                handlers=0
                if self.i<len(self.lines) and self.lines[self.i][0]==indent and self.lines[self.i][2][0]=="catch":
                    _,line,clause=self.lines[self.i];self.i+=1;self.current_line=line
                    if clause==["catch",":"]:
                        self.emit(depth,"except _evo_Exception:")
                    elif len(clause)==3 and clause[-1]==":":
                        name=identifier(clause[1],line)
                        self.emit(depth,"except _evo_Exception as _evo_exc:")
                        self.emit(depth+1,f"{name} = _evo_exception_text(_evo_exc)")
                    else:self.bad(line,"use catch: or catch name:")
                    self.suite(depth+1,indent);handlers+=1
                if self.i<len(self.lines) and self.lines[self.i][0]==indent and self.lines[self.i][2][0]=="finally":
                    _,line,clause=self.lines[self.i];self.i+=1;self.current_line=line
                    if clause!=["finally",":"]:self.bad(line,"use finally:")
                    self.emit(depth,"finally:");self.suite(depth+1,indent);handlers+=1
                if not handlers:self.bad(n,"try requires catch or finally")
                if self.i<len(self.lines) and self.lines[self.i][0]==indent and self.lines[self.i][2][0]=="else":
                    self.bad(self.lines[self.i][1],"try does not support else")
            elif head in ("catch","finally"):
                self.bad(n,f"unexpected {head}; attach it to try")
            elif head=="assert":
                parts=split_top(t[1:],",")
                if len(parts)>2 or not parts[0]:self.bad(n,"use assert condition or assert condition, message")
                condition=expression(parts[0],n)
                message=expression(parts[1],n) if len(parts)==2 else repr(" ".join(parts[0]))
                self.emit(depth,f"if not ({condition}): _evo_assert_fail({n}, {message})")
            elif head=="throws":
                value=expression(t[1:],n)
                self.emit(depth,f"_evo_throws(lambda: {value}, {n}, {' '.join(t[1:])!r})")
            elif head=="test":
                if depth!=0:self.bad(n,"test blocks must be at the top level")
                if len(t)!=3 or t[-1]!=":":self.bad(n,"use test name:")
                name=identifier(t[1],n)
                if any(old==name for old,_ in self.tests):self.bad(n,f"duplicate test name: {name}")
                func=f"_evo_test_{len(self.tests)}"
                self.tests.append((name,func))
                self.emit(depth,f"def {func}():");self.suite(depth+1,indent)
            elif head=="print":
                args=[] if len(t)==1 else [expression(x,n) for x in split_top(t[1:],",")]
                self.emit(depth,f"_evo_print({', '.join(args)})")
            elif head=="return":self.emit(depth,"return"+(" "+expression(t[1:],n) if len(t)>1 else ""))
            elif head=="raise":self.emit(depth,f"_evo_raise({expression(t[1:],n)})")
            elif head in ("break","continue"):
                if len(t)!=1:raise EvoSyntax(f"Line {n}: {head} takes no arguments")
                self.emit(depth,head)
            elif head=="import":
                if t!=["import","math"]:raise EvoSyntax(f"Line {n}: only import math is supported for now")
                self.emit(depth,"import math")
            elif head=="const":raise EvoSyntax(f"Line {n}: const is not implemented yet")
            elif len(t)==2 and t[1] in ("++","--"):
                self.emit(depth,identifier(head,n)+(" += 1" if t[1]=="++" else " -= 1"))
            elif len(t)>=3 and t[1] in ("=","+=","-=","*=","/="):
                self.emit(depth,f"{identifier(head,n)} {t[1]} {expression(t[2:],n)}")
            else:self.emit(depth,expression(t,n))
    def bad(self,n,s):raise EvoSyntax(f"Line {n}: {s}")
    def compile(self):
        if self.lines and self.lines[0][0]!=0:raise EvoSyntax(f"Line {self.lines[0][1]}: program must start without indentation")
        self.block(0,0)
        header="from evo_runtime import *\nfrom evo_runtime import _evo_iter, _evo_print, _evo_raise, _evo_group, _evo_any, _evo_all, _evo_stats, _evo_freq, _evo_order, _evo_unique, _evo_find, _evo_setop, _evo_zip, _evo_flat, _evo_matmul, _evo_mul, _evo_transpose, _evo_shape, _evo_regex_test, _evo_Exception, _evo_exception_text, _evo_assert_fail, _evo_throws, _evo_recover\n"
        source=header+"\n".join(self.out)+"\n"
        try:compile(source,"<generated EVO>","exec")
        except SyntaxError as e:
            index=(e.lineno or 0)-3 # two runtime import lines precede the body
            location=f"Line {self.source_lines[index]}" if 0<=index<len(self.source_lines) else "EVO source"
            raise EvoSyntax(f"{location}: {e.msg}") from e
        return source

def transpile(src):return Compiler(src).compile()

def _source_line(exc,compiler,filename):
    tb=exc.__traceback__
    line=None
    while tb:
        if tb.tb_frame.f_code.co_filename==filename:
            index=tb.tb_lineno-3
            if 0<=index<len(compiler.source_lines):line=compiler.source_lines[index]
        tb=tb.tb_next
    return line

def _execute(src,filename):
    compiler=Compiler(src)
    code=compiler.compile()
    namespace={"__name__":"__main__"}
    try:
        exec(compile(code,filename,"exec"),namespace)
    except Exception as exc:
        line=_source_line(exc,compiler,filename)
        if line is not None:exc._evo_source_line=line
        raise
    return compiler,namespace

def run(src,filename="<EVO>"):
    # EVO executes generated Python. This is NOT a security sandbox.
    _execute(src,filename)

def run_tests(src,filename="<EVO>"):
    compiler,namespace=_execute(src,filename)
    if not compiler.tests:
        print("No EVO tests found.")
        return 1
    passed=0
    for name,func in compiler.tests:
        try:
            namespace[func]()
        except Exception as exc:
            line=_source_line(exc,compiler,filename)
            location=f"Line {line}: " if line is not None and not str(exc).startswith(f"Line {line}:") else ""
            print(f"FAIL {name}: {location}{exc}")
        else:
            passed+=1
            print(f"PASS {name}")
    total=len(compiler.tests)
    print(f"{passed}/{total} tests passed.")
    return 0 if passed==total else 1

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    for name in ("run","check","compile","test"):
        p=sub.add_parser(name);p.add_argument("file",type=Path)
        if name=="compile":p.add_argument("-o","--output",type=Path)
    args=parser.parse_args()
    try:
        src=args.file.read_text(encoding="utf-8-sig")
        if args.command=="run":run(src,str(args.file))
        elif args.command=="check":transpile(src);print("Valid EVO syntax")
        elif args.command=="test":return run_tests(src,str(args.file))
        else:
            out=args.output or args.file.with_suffix(".py")
            if out.resolve()==args.file.resolve():raise EvoSyntax("Output must not overwrite the EVO source.")
            code=transpile(src)
            runtime=Path(__file__).with_name("evo_runtime.py").read_text(encoding="utf-8")
            body=code.split("\n",2)[2]
            standalone=runtime+"\n\n"+body
            compile(standalone,str(out),"exec")
            out.write_text(standalone,encoding="utf-8");print(out)
    except Exception as exc:
        line=getattr(exc,"_evo_source_line",None)
        location=f"Line {line}: " if line is not None and not str(exc).startswith(f"Line {line}:") else ""
        print(f"EVO: {location}{exc}",file=sys.stderr);return 1
    return 0
if __name__=="__main__":sys.exit(main())
