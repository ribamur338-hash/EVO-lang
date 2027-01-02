"""Opt-in restrictive data profile for trusted EVO programs.

This is a defense-in-depth policy, NOT an OS sandbox or a proof of safety.
It filters generated AST and uses an explicit execution namespace.
"""
import ast
import builtins
from types import SimpleNamespace
import evo_runtime as rt

BUILTINS=frozenset("abs min max round sum len sorted range enumerate zip int float str bool list dict any all pow".split())
UTILITIES=frozenset("fold chunks partition spans clamp gcd lcm factorial isprime primes base reverse scan apply rotate runs diff windows rle median dist2 occurs fib digits prod scanmax guardfold maxrun runheads indexof bsearch bounds top merge bfs dfs hops shortpath dijkstra toposort comb perm memo lis lcs editdist subsetsum knapsack".split())
HELPERS=frozenset("_evo_iter _evo_print _evo_raise _evo_group _evo_any _evo_all _evo_stats _evo_freq _evo_order _evo_unique _evo_find _evo_setop _evo_zip _evo_flat _evo_matmul _evo_mul _evo_transpose _evo_shape _evo_regex_test _evo_Exception _evo_exception_text _evo_assert_fail _evo_throws _evo_recover _evo_coalesce _evo_typed".split())
NAMESPACES={"json":("parse","stringify"),"csv":("parse","stringify"),"rx":("scan","replace")}
METHODS=frozenset("append extend pop insert remove clear copy get keys values items setdefault update lower upper strip lstrip rstrip split join replace startswith endswith count index".split())
# Explicitly recognize the AST forms emitted by the current compiler. Unknown
# future constructs fail closed until their policy is reviewed.
NODES=tuple(getattr(ast,n) for n in """
Module Expr Assign AugAssign FunctionDef arguments arg Return If For While
Break Continue Try ExceptHandler Call Name Constant List Tuple Dict Attribute
Subscript Slice Lambda ListComp GeneratorExp comprehension IfExp BoolOp
BinOp UnaryOp Compare Load Store Add Sub Mult Div FloorDiv Mod Pow UAdd USub
Not And Or Eq NotEq Lt LtE Gt GtE In
""".split())

class PolicyError(RuntimeError):pass

def namespace():
    ns={"__name__":"__main__","__builtins__":{n:getattr(builtins,n) for n in BUILTINS}}
    ns.update({n:getattr(rt,n) for n in UTILITIES|HELPERS})
    for name,members in NAMESPACES.items():
        obj=getattr(rt,name)
        ns[name]=SimpleNamespace(**{member:getattr(obj,member) for member in members})
    return ns

def audit(code,source_lines,file):
    # The first two statements are compiler-owned runtime imports. The data
    # runner never executes them, instead supplying the namespace above.
    tree=ast.parse(code)
    body=ast.Module(body=tree.body[2:],type_ignores=[])
    bound=set()
    for node in ast.walk(body):
        if isinstance(node,ast.Name) and isinstance(node.ctx,ast.Store):bound.add(node.id)
        elif isinstance(node,ast.arg):bound.add(node.arg)
        elif isinstance(node,ast.FunctionDef):bound.add(node.name)
        elif isinstance(node,ast.ExceptHandler) and node.name:bound.add(node.name)
    allowed=BUILTINS|UTILITIES|HELPERS|frozenset(NAMESPACES)|bound
    issues=[]
    def reject(node,code,message):
        index=getattr(node,"lineno",2)-3
        line=source_lines[index] if 0<=index<len(source_lines) else None
        issue=dict(file=str(file),line=line,code=code,message=message)
        if issue not in issues:issues.append(issue)
    for node in ast.walk(body):
        if isinstance(node,(ast.Import,ast.ImportFrom)):
            reject(node,"P101","Imports are not permitted in the data profile.")
        elif isinstance(node,ast.Name) and node.id=="_evo_import":
            reject(node,"P101","Local imports are not permitted in the data profile.")
        elif not isinstance(node,NODES):
            reject(node,"P104",f"Unsupported generated construct: {type(node).__name__}")
        elif isinstance(node,ast.Name) and isinstance(node.ctx,ast.Load) and node.id not in allowed:
            reject(node,"P102",f"Name {node.id!r} is not available in the data profile.")
        elif isinstance(node,ast.Attribute):
            if isinstance(node.value,ast.Name) and node.value.id in NAMESPACES:
                permitted=node.attr in NAMESPACES[node.value.id]
            else:permitted=node.attr in METHODS
            if not permitted:reject(node,"P103",f"Attribute {node.attr!r} is not permitted in the data profile.")
    return issues
