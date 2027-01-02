"""Executed local comparisons: fixed trusted code; not model usage."""
import itertools,json,subprocess,sys,timeit,statistics,inspect,functools
import tiktoken
import evo
import evo_runtime as rt

def main():
    enc=[tiktoken.get_encoding(n) for n in ('o200k_base','cl100k_base')]
    cases=[list(x) for n in range(7) for x in itertools.product((-1,0,2),repeat=n)]
    rows={}
    for name,old,new,py,js,oracle in [
        ('diff','solve(x)=(1..x.len).map(x[it]-x[it-1])','solve(x)=diff(x)',
         'def solve(x):return [b-a for a,b in zip(x,x[1:])]',
         'function solve(x){return x.slice(1).map((v,i)=>v-x[i])}',
         lambda x:[b-a for a,b in zip(x,x[1:])]),
        ('windows','solve(x)=(0..(x.len-3+1)).map(x[it:it+3])','solve(x)=windows(x,3)',
         'def solve(x):return [x[i:i+3] for i in range(len(x)-2)]',
         'function solve(x){return x.slice(2).map((_,i)=>x.slice(i,i+3))}',
         lambda x:[x[i:i+3] for i in range(len(x)-2)]),
        ('rle','solve(x)=runs(x,(a,b)=>a==b).map([it[0],it.len])','solve(x)=rle(x)',
         'from itertools import groupby\ndef solve(x):return [[k,len(list(g))] for k,g in groupby(x)]',
         'function solve(x){let r=[];for(let v of x){let a=r.at(-1);if(a&&a[0]===v)a[1]++;else r.push([v,1])}return r}',
         lambda x:[[k,len(list(g))] for k,g in itertools.groupby(x)])]:
        want=[oracle(x) for x in cases]
        sources={'EVO 0.35':old,'EVO 0.36':new,'Python':py,'JavaScript':js}
        for lang,s in sources.items():
            if lang=='JavaScript':
                actual=json.loads(subprocess.run(['node','-e',s+";console.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0,'utf8')).map(solve)))"],input=json.dumps(cases),text=True,capture_output=True,check=True,timeout=15).stdout)
            else:
                if lang.startswith('EVO'):_,ns=evo._execute(s,'<bench>',profile='data')
                else:ns={};exec(s,ns)
                actual=[ns['solve'](x) for x in cases]
            assert actual==want,(name,lang)
        rows[name]={'cases':len(cases),'source':sources,'tokens':{k:[len(e.encode_ordinary(s)) for e in enc] for k,s in sources.items()}}
    # Reconstruct the prior wrapper on the identical function.
    def f(x:'int',y:'int')->'int':return x+y
    sig=inspect.signature(f)
    def before(*args,**kwargs):
        bound=sig.bind(*args,**kwargs);bound.apply_defaults()
        for name,value in bound.arguments.items():
            kind=sig.parameters[name].annotation
            if kind is not inspect.Parameter.empty:rt._evo_type_check(value,kind,f"{f.__name__} argument {name}")
        result=f(*args,**kwargs)
        kind=sig.return_annotation
        if kind is not inspect.Signature.empty:rt._evo_type_check(result,kind,f"{f.__name__} return")
        return result
    after=rt._evo_typed(f)
    assert before(1,2)==after(1,2)
    times={'before':[],'after':[]}
    for i in range(7):
        for k,fn in ([('before',before),('after',after)] if i%2==0 else [('after',after),('before',before)]):
            times[k].append(timeit.timeit(lambda:fn(1,2),number=20000)*1000)
    print(json.dumps({'tokenizers':[e.name for e in enc],'python':sys.version.split()[0],'node':subprocess.check_output(['node','-v'],text=True).strip(),'tasks':rows,
      'totals':{k:[sum(row['tokens'][k][i] for row in rows.values()) for i in range(2)] for k in sources},
      'typed_calls':{'calls_per_sample':20000,'median_ms':{k:statistics.median(v) for k,v in times.items()},'samples_ms':times}},indent=2))
if __name__=='__main__':main()
