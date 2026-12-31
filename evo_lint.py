"""Conservative, nonexecuting EVO type analysis over the generated Python AST.

Only straight-line dataflow is analyzed. Unknowns (including host functions,
branches, callbacks and imported module attributes) are deliberately not errors.
"""
import ast
from dataclasses import dataclass

@dataclass(frozen=True)
class Signature:
    name:str
    params:tuple
    required:int
    result:str|None

def annotation(node):
    return node.value if isinstance(node,ast.Constant) and isinstance(node.value,str) else None

def kind(value):
    return "fn" if isinstance(value,Signature) else value

def possibilities(value):
    value=kind(value)
    if value in (None,"any"):return None
    return {"int","float"} if value=="num" else {value}

def mismatch(expected,actual):
    a,b=possibilities(expected),possibilities(actual)
    return a is not None and b is not None and not a&b

class Analyzer:
    def __init__(self,source_lines,file):
        self.lines=source_lines;self.file=str(file);self.diagnostics=[]
    def error(self,node,code,message):
        index=node.lineno-3
        line=self.lines[index] if 0<=index<len(self.lines) else None
        issue=dict(file=self.file,line=line,code=code,message=message)
        if issue not in self.diagnostics:self.diagnostics.append(issue)
    def expect(self,node,code,context,expected,actual):
        if mismatch(expected,actual):
            self.error(node,code,f"{context}: expected {expected}, got {kind(actual)}")
    def expr(self,node,env,report=True):
        if node is None:return "null"
        if isinstance(node,ast.Constant):
            return {int:"int",float:"float",str:"str",bool:"bool",type(None):"null"}.get(type(node.value))
        if isinstance(node,ast.Name):return env.get(node.id)
        if isinstance(node,ast.Lambda):return "fn" # deferred; do not inspect body
        if isinstance(node,(ast.List,ast.Dict)):
            values=node.elts if isinstance(node,ast.List) else [*node.keys,*node.values]
            for value in values:self.expr(value,env,report)
            return "list" if isinstance(node,ast.List) else "map"
        if isinstance(node,ast.Call):
            fn=self.expr(node.func,env,report)
            args=[self.expr(a,env,report) for a in node.args]
            if isinstance(fn,Signature):
                if report:
                    if not fn.required<=len(args)<=len(fn.params):
                        self.error(node,"E102",f"{fn.name}: expected {fn.required}..{len(fn.params)} arguments, got {len(args)}")
                    for (name,expected),actual in zip(fn.params,args):
                        self.expect(node,"E101",f"{fn.name} argument {name}",expected,actual)
                return fn.result
            return None
        if isinstance(node,ast.BinOp):
            left=kind(self.expr(node.left,env,report));right=kind(self.expr(node.right,env,report))
            numeric={"int","float","num"}
            if isinstance(node.op,ast.Add) and left==right and left in ("str","list"):return left
            if isinstance(node.op,ast.Mult):
                if left in ("str","list") and right=="int":return left
                if right in ("str","list") and left=="int":return right
            if left in numeric and right in numeric:
                if isinstance(node.op,ast.Div):return "float"
                if isinstance(node.op,(ast.Add,ast.Sub,ast.Mult,ast.FloorDiv,ast.Mod)):
                    return "float" if "float" in (left,right) else "num" if "num" in (left,right) else "int"
            # Exact built-in operands; intentionally ignore dynamic/abstract types.
            if report and isinstance(node.op,ast.Add) and left in {"int","float","str","list","map","null","bool"} and right in {"int","float","str","list","map","null","bool"}:
                if not (left in {"int","float","bool"} and right in {"int","float","bool"}):
                    self.error(node,"E105",f"cannot add {left} and {right}")
            return None
        if isinstance(node,ast.UnaryOp):
            value=kind(self.expr(node.operand,env,report))
            if isinstance(node.op,ast.Not):return "bool"
            return value if value in ("int","float","num") else None
        if isinstance(node,ast.Compare):
            self.expr(node.left,env,report)
            for value in node.comparators:self.expr(value,env,report)
            return "bool"
        if isinstance(node,ast.IfExp):
            self.expr(node.test,env,report)
            a=self.expr(node.body,env,False);b=self.expr(node.orelse,env,False)
            return a if a==b else None
        if isinstance(node,ast.BoolOp):
            self.expr(node.values[0],env,report)
            return None
        if isinstance(node,ast.Subscript):
            self.expr(node.value,env,report);self.expr(node.slice,env,report)
        elif isinstance(node,ast.Attribute):self.expr(node.value,env,report)
        return None
    def function(self,node,env):
        args=node.args.args
        params=tuple((a.arg,annotation(a.annotation)) for a in args)
        required=len(args)-len(node.args.defaults)
        sig=Signature(node.name,params,required,annotation(node.returns))
        for (name,expected),value in zip(params[required:],node.args.defaults):
            self.expect(value,"E104",f"{node.name} default {name}",expected,self.expr(value,env))
        # Function globals/closure bindings can change before invocation.
        local=dict(params)
        self.suite(node.body,local,sig)
        return sig
    def suite(self,nodes,env,sig=None):
        uncertain=False
        for node in nodes:
            if isinstance(node,ast.FunctionDef):
                env[node.name]=self.function(node,env)
            elif isinstance(node,ast.Assign):
                value=self.expr(node.value,env)
                for target in node.targets:
                    if isinstance(target,ast.Name):env[target.id]=value
                    else:self.expr(target,env)
            elif isinstance(node,ast.AugAssign):
                self.expr(node.value,env)
                if isinstance(node.target,ast.Name):env[node.target.id]=None
            elif isinstance(node,ast.Expr):
                self.expr(node.value,env)
                if isinstance(node.value,ast.Call) and isinstance(node.value.func,ast.Name) and node.value.func.id=="_evo_raise":
                    return
            elif isinstance(node,ast.Return):
                value=self.expr(node.value,env)
                if sig:self.expect(node,"E103",f"{sig.name} return",sig.result,value)
                return
            elif isinstance(node,(ast.Import,ast.ImportFrom)):
                for alias in node.names:env.pop(alias.asname or alias.name.split(".")[0],None)
            else:
                # Do not speculate about mutation, reachability or exceptions.
                env.clear();uncertain=True
        if sig and not uncertain and nodes:
            self.expect(nodes[-1],"E103",f"{sig.name} implicit return",sig.result,"null")

def analyze(code,source_lines,file):
    analyzer=Analyzer(source_lines,file)
    analyzer.suite(ast.parse(code).body,{})
    return analyzer.diagnostics
