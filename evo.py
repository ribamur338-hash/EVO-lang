"""EVO 0.1 experimental: lexer, parser, Python transpiler and run/check CLI."""
import argparse
import ast
import keyword
import re
import sys
from pathlib import Path

class EvoSyntax(Exception): pass

# Range is deliberately a separate token: 0..10 is not a float.
TOKEN = re.compile(r'''\s+|\#.*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\d+(?:\.(?!\.)\d+)?(?:[eE][+-]?\d+)?|[A-Za-z_][A-Za-z_0-9]*|=>|\.\.|\+\+|--|\+=|-=|\*=|/=|==|!=|<=|>=|\*\*|//|[()\[\]{}.,:;?+*/%<>=!&|~-]''')
NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9]*\Z")
RESERVED = set("fn print null true false and or not if else elif for in while break continue return raise import it const".split())
OPS = {"or":10,"and":20,"in":30,"==":30,"!=":30,"<":30,">":30,"<=":30,">=":30,"..":35,"+":40,"-":40,"*":50,"/":50,"//":50,"%":50,"**":60}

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
            lhs=f"({op}{self.expr(55 if tok!='not' else 25,stop)})"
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
            try:lhs=repr(ast.literal_eval(tok))
            except (ValueError,SyntaxError):self.err("invalid number")
        else: lhs=identifier(tok,self.line,allow_it=self.it_depth>0)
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
                if name in ("len","sum") and self.peek()!="(":
                    lhs=f"{'len' if name=='len' else 'sum'}({lhs})";continue
                if name in ("map","filter","count","sum") and self.accept("("):
                    self.it_depth+=1
                    try:
                        val=self.expr(stop=("if",))
                        pred=None
                        if self.accept("if"):
                            if name!="sum":self.err("the 'if' guard is only supported in sum")
                            pred=self.expr()
                        self.need(")")
                    finally:self.it_depth-=1
                    if name=="map":lhs=f"[{val} for it in {lhs}]"
                    elif name=="filter":lhs=f"[it for it in {lhs} if {val}]"
                    elif name=="count":lhs=f"sum(1 for it in {lhs} if {val})"
                    else:lhs=f"sum({val} for it in {lhs}"+(f" if {pred}" if pred is not None else "")+")"
                    continue
                lhs=f"{lhs}.{name}";continue
            if tok=="?" and minp<=5:
                self.take();yes=self.expr();self.need(":");no=self.expr(5,stop);lhs=f"({yes} if {lhs} else {no})";continue
            p=OPS.get(tok,-1)
            if p<minp:break
            self.take()
            rhs=self.expr(p if tok=="**" else p+1,stop)
            lhs=f"range({lhs}, {rhs})" if tok==".." else f"({lhs} {tok} {rhs})"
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
        self.lines=[];self.out=[];self.i=0
        for num,line in enumerate(src.splitlines(),1):
            prefix=line[:len(line)-len(line.lstrip())]
            if "\t" in prefix:raise EvoSyntax(f"Line {num}: use spaces, not tabs")
            ts=lex(line.lstrip(),num)
            if ts:self.lines.append((len(prefix),num,ts))
    def emit(self,depth,line):self.out.append("    "*depth+line)
    def suite(self,depth,indent):
        if self.i>=len(self.lines) or self.lines[self.i][0]<=indent:raise EvoSyntax("Expected an indented block")
        self.block(depth,self.lines[self.i][0])
    def block(self,depth,indent):
        while self.i<len(self.lines):
            ind,n,t=self.lines[self.i]
            if ind<indent:return
            if ind>indent:raise EvoSyntax(f"Line {n}: unexpected indentation")
            self.i+=1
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
        if self.lines and self.lines[0][0]!=0:raise EvoSyntax("Program must start without indentation")
        self.block(0,0)
        header="from evo_runtime import *\nfrom evo_runtime import _evo_iter, _evo_print, _evo_raise\n"
        source=header+"\n".join(self.out)+"\n"
        try:compile(source,"<generated EVO>","exec")
        except SyntaxError as e:raise EvoSyntax(f"Structural error: {e.msg} (generated Python line {e.lineno})") from e
        return source

def transpile(src):return Compiler(src).compile()

def run(src,filename="<EVO>"):
    code=transpile(src)
    # EVO executes generated Python. This is NOT a security sandbox.
    exec(compile(code,filename,"exec"),{"__name__":"__main__"})

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    for name in ("run","check","compile"):
        p=sub.add_parser(name);p.add_argument("file",type=Path)
        if name=="compile":p.add_argument("-o","--output",type=Path)
    args=parser.parse_args()
    try:
        src=args.file.read_text(encoding="utf-8-sig")
        if args.command=="run":run(src,str(args.file))
        elif args.command=="check":transpile(src);print("Valid EVO syntax")
        else:
            out=args.output or args.file.with_suffix(".py")
            if out.resolve()==args.file.resolve():raise EvoSyntax("Output must not overwrite the EVO source.")
            code=transpile(src)
            runtime=Path(__file__).with_name("evo_runtime.py").read_text(encoding="utf-8")
            body=code.split("\n",2)[2]
            standalone=runtime+"\n\n"+body
            compile(standalone,str(out),"exec")
            out.write_text(standalone,encoding="utf-8");print(out)
    except (EvoSyntax,OSError,RuntimeError,ValueError,TypeError,NameError,ZeroDivisionError) as exc:
        print(f"EVO: {exc}",file=sys.stderr);return 1
    return 0
if __name__=="__main__":sys.exit(main())
