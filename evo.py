"""EVO 0.35 experimental: lexer, parser, Python transpiler and run/check CLI."""
import argparse
import ast
import keyword
import json as _cli_json
import math
import re
import sys
from pathlib import Path

class EvoSyntax(Exception): pass

class EvoIncomplete(EvoSyntax):
    """A committed line ended at a parser-recognized open block."""
    def __init__(self,line,message,kind,indent):
        super().__init__(f"Line {line}: {message}")
        self.line,self.kind,self.indent=line,kind,indent

# Range is deliberately a separate token: 0..10 is not a float.
TOKEN = re.compile(r'''\s+|\#.*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\d+(?:\.(?!\.)\d+)?(?:[eE][+-]?\d+)?|[A-Za-z_][A-Za-z_0-9]*|=>|\.\*|\.\.|\+\+|--|\+=|-=|\*=|/=|==|!=|!\?|\?\?|<=|>=|\*\*|//|[()\[\]{}.,:;?+*/%<>=!&|~^@\\-]''')
NAME = re.compile(r"[A-Za-z_][A-Za-z_0-9]*\Z")
RESERVED = set("fn print null true false and or not if else elif for in while break continue return raise import it const try catch finally assert throws test".split())
SET_OPS={"|":"union","&":"intersection","^":"symmetric","\\":"difference"}
COMPARISONS = {"in","==","!=","<",">","<=",">=","~"}
OPS = {"!?":7,"??":8,"or":10,"and":20,"in":30,"~":30,"==":30,"!=":30,"<":30,">":30,"<=":30,">=":30,"|":31,"^":32,"&":33,"\\":33,"..":35,"+":40,"-":40,"*":50,"@":50,".*":50,"/":50,"//":50,"%":50,"**":60}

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
        # Arrow functions bind less tightly than other expressions. Parenthesize
        # a function when using it as an operand or calling it immediately.
        if minp==0:
            end=None
            if self.peek()=="(":
                end=closing_paren(self.t,self.i,self.line)
            elif self.i+1<len(self.t) and self.t[self.i+1]=="=>":
                end=self.i
            if end is not None and end+1<len(self.t) and self.t[end+1]=="=>":
                raw=self.t[self.i+1:end] if self.peek()=="(" else [self.peek()]
                params=parameters(raw,self.line,defaults=False)
                self.i=end+2
                return f"(lambda {', '.join(params)}: {self.expr(stop=stop)})"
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
                self.take();yes=self.expr();self.need(":");no=self.expr(5,stop)
                lhs=f"({yes})" if lhs=="True" else f"({no})" if lhs=="False" else f"({yes} if {lhs} else {no})"
                continue
            p=OPS.get(tok,-1)
            if p<minp:break
            if tok in COMPARISONS:
                if compared:self.err("chained comparisons are not supported; use and")
                compared=True
            self.take()
            rhs=self.expr(p if tok in ("**","!?","??") else p+1,stop)
            if tok=="!?":lhs=f"_evo_recover(lambda: {lhs}, lambda: {rhs})"
            elif tok=="??":lhs=f"_evo_coalesce({lhs}, lambda: {rhs})"
            elif tok in SET_OPS:lhs=f"_evo_setop({lhs}, {rhs}, {SET_OPS[tok]!r})"
            elif tok=="~":lhs=f"_evo_regex_test({lhs}, {rhs})"
            elif tok=="@":lhs=f"_evo_matmul({lhs}, {rhs})"
            elif tok==".*":lhs=f"_evo_mul({lhs}, {rhs})"
            elif tok=="..":lhs=f"range({lhs}, {rhs})"
            elif tok in ("and","or") and lhs in ("True","False"):
                # Literal left operands can be folded without evaluating RHS.
                lhs=f"({rhs})" if (lhs=="True")== (tok=="and") else lhs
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

def closing_paren(tokens,start,line):
    depth=0
    for i in range(start,len(tokens)):
        if tokens[i]=="(":depth+=1
        elif tokens[i]==")":
            depth-=1
            if depth==0:return i
    raise EvoSyntax(f"Line {line}: missing )")

TYPES={"int","float","num","str","bool","list","map","null","fn","any"}

def type_name(token,line):
    if token not in TYPES:raise EvoSyntax(f"Line {line}: unknown type {token!r}")
    return token

def parameters(tokens,line,*,defaults,types=False):
    if not tokens:return []
    names=set();params=[];optional=False
    for part in split_top(tokens,","):
        if not part:raise EvoSyntax(f"Line {line}: empty parameter")
        kind=None
        if types and len(part)>1 and NAME.fullmatch(part[1]):
            kind=type_name(part[0],line)
            part=part[1:]
        name=identifier(part[0],line)
        if name in names:raise EvoSyntax(f"Line {line}: duplicate parameters")
        names.add(name)
        decl=f"{name}: {kind!r}" if kind else name
        if len(part)==1:
            if optional:raise EvoSyntax(f"Line {line}: required parameter after default")
            params.append(decl)
        elif defaults and len(part)>2 and part[1]=="=":
            optional=True
            params.append(f"{decl}={expression(part[2:],line)}")
        else:raise EvoSyntax(f"Line {line}: invalid parameter")
    return params

ASSIGNMENTS={"=","+=","-=","*=","/=","++","--"}

def assignment_statement(tokens,line):
    depth=0
    for i,token in enumerate(tokens):
        if token in ("(","[","{"):depth+=1
        elif token in (")","]","}"):depth-=1
        elif depth==0 and token in ASSIGNMENTS:
            target=Expr(tokens[:i],line)
            name=identifier(target.take(),line)
            lhs=name
            while target.peek():
                target.need("[")
                index=target.expr()
                target.need("]")
                lhs+=f"[{index}]"
            rhs=tokens[i+1:]
            if token in ("++","--"):
                if rhs:target.err("increment and decrement take no value")
                statement=lhs+(" += 1" if token=="++" else " -= 1")
            else:
                statement=f"{lhs} {token} {expression(rhs,line)}"
            return statement, name if lhs==name else None
    return None

def _lex_source_line(line,num):
    """Lex one physical line with the normal indentation rules."""
    prefix=line[:len(line)-len(line.lstrip())]
    if "\t" in prefix:raise EvoSyntax(f"Line {num}: use spaces, not tabs")
    ts=lex(line.lstrip(),num)
    return (len(prefix),num,ts) if ts else None

class Compiler:
    def __init__(self,src,*,_lex_cache=None):
        self.lines=[];self.out=[];self.source_lines=[];self.tests=[];self.imports=[];self.exports=set();self.module_lines={};self.diagnostics=[];self.i=0;self.current_line=0
        for num,line in enumerate(src.splitlines(),1):
            if _lex_cache is not None and line in _lex_cache:
                saved=_lex_cache[line]
                record=(saved[0],num,saved[1]) if saved is not None else None
            else:
                record=_lex_source_line(line,num)
                # Cache only successful lexing, with bounded entries and
                # line size. Keep physical source locations candidate-local.
                if _lex_cache is not None and len(_lex_cache)<1024 and len(line)<=512:
                    _lex_cache[line]=(record[0],record[2]) if record else None
            if record:self.lines.append(record)
    @classmethod
    def _from_lexed_lines(cls,lines):
        # Stream owns these private line records. The parser reads tokens;
        # copying the outer list prevents it from changing the stream's list.
        compiler=cls("")
        compiler.lines=list(lines)
        return compiler
    def emit(self,depth,line):
        self.out.append("    "*depth+line)
        self.source_lines.append(self.current_line)
    def suite(self,depth,indent):
        if self.i>=len(self.lines):raise EvoIncomplete(self.current_line,"expected an indented block","suite",indent)
        if self.lines[self.i][0]<=indent:raise EvoSyntax(f"Line {self.current_line}: expected an indented block")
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
                if len(t)<5:raise EvoSyntax(f"Line {n}: invalid function")
                result=None
                if t[2]=="(":start=2
                elif len(t)>=6 and t[3]=="(":
                    result=type_name(t[1],n);start=3
                else:raise EvoSyntax(f"Line {n}: invalid function")
                name=identifier(t[start-1],n)
                if depth==0 and not name.startswith("_"):self.exports.add(name)
                j=closing_paren(t,start,n)
                params=parameters(t[start+1:j],n,defaults=True,types=True)
                if result or any(":" in p.split("=",1)[0] for p in params):
                    self.emit(depth,"@_evo_typed")
                annotation=f" -> {result!r}" if result else ""
                self.emit(depth,f"def {name}({', '.join(params)}){annotation}:")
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
                if not handlers:
                    if self.i>=len(self.lines):raise EvoIncomplete(n,"try requires catch or finally","handler",indent)
                    self.bad(n,"try requires catch or finally")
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
                if len(t) not in (2,4) or (len(t)==4 and t[2]!="as"):
                    self.bad(n,"use import name or import name as alias")
                name=identifier(t[1],n)
                alias=identifier(t[3],n) if len(t)==4 else name
                if name=="math":
                    self.emit(depth,"import math"+(f" as {alias}" if alias!="math" else ""))
                else:
                    if depth!=0:self.bad(n,"local imports must be at the top level")
                    self.imports.append((name,n))
                    self.emit(depth,f"{alias} = _evo_import({name!r})")
            elif head=="const":raise EvoSyntax(f"Line {n}: const is not implemented yet")
            else:
                # Julia-inspired compact declaration. A call followed by "="
                # was not a valid assignment in earlier EVO versions.
                if len(t)>=4 and NAME.fullmatch(head) and t[1]=="(":
                    j=closing_paren(t,1,n)
                    if j+1<len(t) and t[j+1]=="=":
                        name=identifier(head,n)
                        params=parameters(t[2:j],n,defaults=True)
                        if depth==0 and not name.startswith("_"):self.exports.add(name)
                        self.emit(depth,f"def {name}({', '.join(params)}):")
                        self.emit(depth+1,"return "+expression(t[j+2:],n))
                        continue
                assignment=assignment_statement(t,n)
                if assignment:
                    statement,name=assignment
                    if depth==0 and name and not name.startswith("_"):self.exports.add(name)
                    self.emit(depth,statement)
                else:self.emit(depth,expression(t,n))
    def bad(self,n,s):raise EvoSyntax(f"Line {n}: {s}")
    def compile(self,*,execution_filename=None):
        if self.lines and self.lines[0][0]!=0:raise EvoSyntax(f"Line {self.lines[0][1]}: program must start without indentation")
        self.block(0,0)
        header="from evo_runtime import *\nfrom evo_runtime import _evo_iter, _evo_print, _evo_raise, _evo_group, _evo_any, _evo_all, _evo_stats, _evo_freq, _evo_order, _evo_unique, _evo_find, _evo_setop, _evo_zip, _evo_flat, _evo_matmul, _evo_mul, _evo_transpose, _evo_shape, _evo_regex_test, _evo_Exception, _evo_exception_text, _evo_assert_fail, _evo_throws, _evo_recover, _evo_coalesce, _evo_module_loader, _evo_typed\n"
        source=header+"\n".join(self.out)+"\n"
        try:checked=compile(source,execution_filename if execution_filename is not None else "<generated EVO>","exec")
        except SyntaxError as e:
            index=(e.lineno or 0)-3 # two runtime import lines precede the body
            location=f"Line {self.source_lines[index]}" if 0<=index<len(self.source_lines) else "EVO source"
            raise EvoSyntax(f"{location}: {e.msg}") from e
        self._execution_code=checked if execution_filename is not None and not self.imports else None
        return source

def _prepare(src,filename=None,*,lint=False,for_execution=False):
    compiler=Compiler(src)
    code=compiler.compile(execution_filename=filename if for_execution else None)
    if lint:
        from evo_lint import analyze,analyze_module
    if not compiler.imports:
        if lint:compiler.diagnostics.extend(analyze(code,compiler.source_lines,filename or "<EVO>"))
        return compiler,code
    if not filename or str(filename).startswith("<"):
        raise EvoSyntax("Local imports require a source file path.")
    rootfile=Path(filename).resolve()
    root=rootfile.parent
    graph={}
    facts={}
    visiting=[]
    def visit(name,line):
        path=(root/(name+".evo")).resolve()
        if path.parent!=root:
            raise EvoSyntax(f"Line {line}: module must be a file in the source directory: {name}")
        if path==rootfile or name in visiting:
            raise EvoSyntax(f"Line {line}: circular import: {' -> '.join(visiting+[name])}")
        if name in graph:return
        try:text=path.read_text(encoding="utf-8-sig")
        except OSError as exc:raise EvoSyntax(f"Line {line}: cannot read local module {name}.evo: {exc}") from exc
        visiting.append(name)
        try:
            module=Compiler(text)
            generated=module.compile()
            for dep,dep_line in module.imports:visit(dep,dep_line)
            if lint:
                diagnostics,fact=analyze_module(generated,module.source_lines,name+".evo",facts,module.exports)
                compiler.diagnostics.extend(diagnostics)
                facts[name]=fact
        except EvoSyntax as exc:
            raise EvoSyntax(f"{name}.evo: {exc}") from exc
        visiting.pop()
        label=f"<EVO module {name}.evo>"
        graph[name]=(generated.split("\n",2)[2],label,sorted(module.exports))
        compiler.module_lines[label]=module.source_lines
    for name,line in compiler.imports:visit(name,line)
    if lint:compiler.diagnostics.extend(analyze(code,compiler.source_lines,filename or "<EVO>",facts))
    header1,header2,body=code.split("\n",2)
    bootstrap=f"_evo_import = _evo_module_loader({graph!r}, globals())"
    code=header1+"\n"+header2+"\n"+bootstrap+"\n"+body
    compiler.source_lines.insert(0,None)
    return compiler,code

def transpile(src,filename=None):return _prepare(src,filename)[1]

def lint_source(src,filename=None):return _prepare(src,filename,lint=True)[0].diagnostics

def _source_location(exc,compiler,filename):
    tb=exc.__traceback__
    location=(None,None)
    while tb:
        path=tb.tb_frame.f_code.co_filename
        if path==filename:
            index=tb.tb_lineno-3
            if 0<=index<len(compiler.source_lines):location=(None,compiler.source_lines[index])
        elif path in compiler.module_lines:
            index=tb.tb_lineno-1
            lines=compiler.module_lines[path]
            if 0<=index<len(lines):location=(path[len("<EVO module "):-1],lines[index])
        tb=tb.tb_next
    return location

def _source_line(exc,compiler,filename):
    return _source_location(exc,compiler,filename)[1]

def audit_source(src,filename="<EVO>"):
    from evo_policy import audit
    compiler=Compiler(src)
    code=compiler.compile()
    return audit(code,compiler.source_lines,filename)

def _execute(src,filename,profile=None):
    filename=str(filename)
    if profile=="data":
        from evo_policy import audit,namespace as data_namespace,PolicyError
        compiler=Compiler(src)
        code=compiler.compile()
        issues=audit(code,compiler.source_lines,filename)
        if issues:
            issue=issues[0]
            raise PolicyError(f"Line {issue['line']} {issue['code']}: {issue['message']}")
        # Keep the original line offsets while omitting both host imports.
        code="\n\n"+code.split("\n",2)[2]
        namespace=data_namespace()
    elif profile is None:
        compiler,code=_prepare(src,filename,for_execution=True)
        namespace={"__name__":"__main__"}
    else:raise ValueError(f"Unknown profile: {profile}")
    try:
        executable=compiler._execution_code if profile is None else None
        exec(executable if executable is not None else compile(code,filename,"exec"),namespace)
    except Exception as exc:
        path,line=_source_location(exc,compiler,filename)
        if line is not None:exc._evo_source_line=line
        if path:exc._evo_source_file=path
        raise
    return compiler,namespace

def run(src,filename="<EVO>",profile=None):
    # EVO executes generated Python. This is NOT a security sandbox.
    _execute(src,filename,profile)

def run_tests(src,filename="<EVO>",profile=None):
    compiler,namespace=_execute(src,filename,profile)
    if not compiler.tests:
        print("No EVO tests found.")
        return 1
    passed=0
    for name,func in compiler.tests:
        try:
            namespace[func]()
        except Exception as exc:
            path,line=_source_location(exc,compiler,filename)
            location=f"Line {line}: " if line is not None and not str(exc).startswith(f"Line {line}:") else ""
            if path:location=path+": "+location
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
    for name in ("run","check","compile","test","lint","fix","audit"):
        p=sub.add_parser(name);p.add_argument("file",type=Path)
        if name=="compile":p.add_argument("-o","--output",type=Path)
        if name=="lint":
            p.add_argument("--json",action="store_true")
            p.add_argument("--hints",action="store_true")
        if name=="fix":p.add_argument("--apply",action="store_true")
        if name in ("run","test"):p.add_argument("--profile",choices=("data",))
        if name=="audit":p.add_argument("--json",action="store_true")
    p=sub.add_parser("stream",help="line-boundary compiler checkpoints; no execution")
    p.add_argument("file",help="source path or - for stdin")
    p.add_argument("--profile",choices=("data",))
    p=sub.add_parser("constrain",help="finite compiler-validated suffix token mask (requires tiktoken)")
    p.add_argument("request",type=Path)
    p.add_argument("--encoding",choices=("o200k_base","cl100k_base"),default="o200k_base")
    p.add_argument("--profile",choices=("data",))
    p.add_argument("--emitted",type=int,nargs="*",help="return only next allowed token IDs and terminal")
    p=sub.add_parser("syntax-fix",help="preview unique missing block-colon repairs")
    p.add_argument("file",type=Path)
    p.add_argument("--apply",action="store_true")
    p.add_argument("--json",action="store_true")
    p.add_argument("--profile",choices=("data",))
    p.add_argument("--max-edits",type=int,default=1,choices=(1,2,3))
    p=sub.add_parser("optimize",help="preview AST-equivalent token minimization (requires tiktoken)")
    p.add_argument("file",type=Path)
    p.add_argument("--apply",action="store_true")
    p.add_argument("--json",action="store_true")
    p.add_argument("--max-checks",type=int,default=512)
    p=sub.add_parser("validate",help="nonexecuting parser/policy gate; compact JSON")
    p.add_argument("file",help="source path or - for stdin")
    p.add_argument("--profile",choices=("data",))
    feedback=p.add_mutually_exclusive_group()
    feedback.add_argument("--plain",action="store_true",help="minimal text feedback")
    feedback.add_argument("--brief",action="store_true",help="short human-readable diagnostics")
    feedback.add_argument("--packet",action="store_true",help="lossless feedback packet v1")
    p=sub.add_parser("limit",help="Linux resource-limited data execution (trusted code only)")
    p.add_argument("file",type=Path)
    p.add_argument("--test",action="store_true")
    p.add_argument("--wall",type=float,default=3.0)
    p.add_argument("--cpu",type=int,default=2)
    p.add_argument("--memory",type=int,default=128)
    p.add_argument("--output",type=int,default=65536)
    p.add_argument("--json",action="store_true")
    sub.add_parser("spec",help="emit machine-readable grammar metadata")
    g=sub.add_parser("guide",help="print agent guide");g.add_argument("--style",choices=("quick","compact","selective","lean","full"),default="quick")
    g.add_argument("--task",help="public task text for selective guide")
    g.add_argument("--category",default="general",help="optional task category for selective guide")
    g.add_argument("--mode",choices=("function","project","repair"),default="function")
    args=parser.parse_args()
    try:
        if args.command=="spec":
            from evo_spec import manifest
            print(_cli_json.dumps(manifest(),separators=(",",":")))
            return 0
        if args.command=="guide":
            if args.style in ("selective","lean"):
                if args.style=="lean":from evo_bench.lean import render
                else:from evo_bench.selective import render
                if args.task is None:raise ValueError("Selective guide requires --task")
                print(render(args.task,args.category,args.mode),end="")
                return 0
            print(Path(__file__).with_name({"quick":"AI_QUICK.md","compact":"AI_COMPACT.md","full":"AI_GUIDE.md"}[args.style]).read_text(encoding="utf-8"),end="")
            return 0
        if args.command=="stream":
            from evo_stream import cli
            return cli(args.file,args.profile=="data")
        if args.command=="constrain":
            from evo_constrain import cli
            return cli(args.request,args.encoding,args.profile=="data",args.emitted)
        if args.command=="syntax-fix":
            from evo_syntaxfix import cli
            return cli(args.file,args.apply,args.json,args.profile=="data",args.max_edits)
        if args.command=="optimize":
            from evo_optimize import cli
            return cli(args.file,args.apply,args.json,args.max_checks)
        if args.command=="validate":
            from evo_validate import validate,format_plain
            source=sys.stdin.read() if args.file=="-" else Path(args.file).read_text(encoding="utf-8-sig")
            result=validate(source,data=args.profile=="data")
            from evo_feedback import format_brief,format_packet
            print(format_packet(result) if args.packet else format_brief(result) if args.brief else format_plain(result) if args.plain else _cli_json.dumps(result,ensure_ascii=False,separators=(",",":")))
            return int(not result["ok"])
        if args.command=="limit":
            from evo_limits import execute,MAX_SOURCE
            with args.file.open("rb") as f:raw=f.read(MAX_SOURCE+1)
            if len(raw)>MAX_SOURCE:raise ValueError("Source exceeds 256 KiB")
            result=execute(raw.decode("utf-8-sig"),mode="test" if args.test else "run",
                           wall=args.wall,cpu=args.cpu,memory=args.memory,output=args.output)
            if args.json:print(_cli_json.dumps(result,ensure_ascii=False,separators=(",",":")))
            else:
                print(result["stdout"],end="")
                print(result["stderr"],end="",file=sys.stderr)
                if result["status"]!="ok":print(f"EVO: {result['status']}",file=sys.stderr)
            return int(result["status"]!="ok")
        src=args.file.read_text(encoding="utf-8-sig")
        if args.command=="audit":
            issues=audit_source(src,str(args.file))
            if args.json:print(_cli_json.dumps(issues,separators=(",",":")))
            elif issues:
                for d in issues:print(f"{d['file']}:{d['line']} {d['code']}: {d['message']}")
            else:print("Data profile audit passed (not a sandbox).")
            return int(bool(issues))
        if args.command=="fix":
            from evo_repair import cli
            return cli(args.file,args.apply)
        if args.command=="run":run(src,str(args.file),args.profile)
        elif args.command=="check":transpile(src,str(args.file));print("Valid EVO syntax")
        elif args.command=="test":return run_tests(src,str(args.file),args.profile)
        elif args.command=="lint":
            diagnostics=lint_source(src,str(args.file))
            if args.json:print(_cli_json.dumps(diagnostics,ensure_ascii=False,separators=(",",":")))
            elif diagnostics:
                for d in diagnostics:
                    hint=f" | {d['hint']}" if args.hints else ""
                    print(f"{d['file']}:{d['line']} {d['code']}: {d['message']}{hint}")
            else:print("No static diagnostics")
            return int(bool(diagnostics))
        else:
            out=args.output or args.file.with_suffix(".py")
            if out.resolve()==args.file.resolve():raise EvoSyntax("Output must not overwrite the EVO source.")
            code=transpile(src,str(args.file))
            runtime=Path(__file__).with_name("evo_runtime.py").read_text(encoding="utf-8")
            body=code.split("\n",2)[2]
            standalone=runtime+"\n\n"+body
            compile(standalone,str(out),"exec")
            out.write_text(standalone,encoding="utf-8");print(out)
    except Exception as exc:
        line=getattr(exc,"_evo_source_line",None)
        location=f"Line {line}: " if line is not None and not str(exc).startswith(f"Line {line}:") else ""
        path=getattr(exc,"_evo_source_file",None)
        if path:location=path+": "+location
        print(f"EVO: {location}{exc}",file=sys.stderr);return 1
    return 0
if __name__=="__main__":sys.exit(main())
