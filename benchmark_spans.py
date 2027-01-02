"""Offline development comparison. Only trusted, fixed functions are evaluated."""
import itertools, json, shutil, subprocess, sys
from pathlib import Path
import tiktoken
import evo

def encodings():
    return [tiktoken.get_encoding(n) for n in ('o200k_base','cl100k_base')]

def compact(x):
    return json.dumps(x,separators=(',',':'))

def oracle(xs,p):
    mask=''.join('1' if p(x) else '0' for x in xs)
    import re
    return [list(m.span()) for m in re.finditer('1+',mask)]

def evaluate():
    enc=encodings()
    def cost(s):return [len(e.encode_ordinary(s)) for e in enc]
    rows={}
    samples={}
    assert shutil.which('node'), 'Requires Node.js'
    for name,p,alphabet,condition in [
        ('mask',bool,[0,1],'v'),('hot',lambda x:x>=70,[69,70,71],'v>=70'),
        ('zero',lambda x:x==0,[-1,0,1],'v==0'),('negative',lambda x:x<0,[-1,0,1],'v<0')]:
        cases=[list(x) for n in range(9 if name=='mask' else 6) for x in itertools.product(alphabet,repeat=n)]
        want=[oracle(x,p) for x in cases]
        samples[name]=(cases,want)
        ev=condition.replace('v','x[it]')
        py=condition
        js=condition.replace('v','x[i]')
        src={
          'EVO 0.35':f'solve(x)=runs((0..x.len).filter({ev}),(a,b)=>a+1==b).map([it[0],it[-1]+1])',
          'EVO + spans':'solve(x)=spans(x'+('' if name=='mask' else ',v=>'+condition)+')',
          'Python':f'def solve(x):\n r=[]\n for i,v in enumerate(x):\n  if {py}:\n   if r and r[-1][1]==i:r[-1][1]+=1\n   else:r.append([i,i+1])\n return r',
          'JavaScript':f'function solve(x){{let r=[];for(let i=0;i<x.length;i++)if({js}){{let a=r.at(-1);if(a&&a[1]==i)a[1]++;else r.push([i,i+1])}}return r}}'
        }
        for lang,s in src.items():
            if lang=='JavaScript':
                cmd=s+";console.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0,'utf8')).map(solve)))"
                actual=json.loads(subprocess.run(['node','-e',cmd],input=compact(cases),text=True,capture_output=True,check=True,timeout=15).stdout)
            else:
                if lang.startswith('EVO'):
                    _,ns=evo._execute(s,'<benchmark>',profile='data')
                else:
                    ns={}
                    exec(s,ns)
                actual=[ns['solve'](x[:]) for x in cases]
            assert actual==want,(name,lang)
        rows[name]={'cases':len(cases),'source':src,'tokens':{k:cost(v) for k,v in src.items()}}
    totals={k:[sum(row['tokens'][k][i] for row in rows.values()) for i in range(2)] for k in src}
    shared={}
    shared['EVO 0.35']=rows['mask']['source']['EVO 0.35'].replace('solve(x)','f(x)')+'\na(x)=f(x)\nb(x)=f(x.map(it>=70))\nc(x)=f(x.map(it==0))\nd(x)=f(x.map(it<0))'
    shared['EVO + spans']='\n'.join(row['source']['EVO + spans'].replace('solve',k) for k,row in zip('abcd',rows.values()))
    for source in shared.values():
        _,ns=evo._execute(source,'<shared>',profile='data')
        for k,(cases,want) in zip('abcd',samples.values()):
            assert [ns[k](x) for x in cases]==want
    shared={k:{'source':v,'tokens':cost(v)} for k,v in shared.items()}
    wire={}
    for name,x in {'long':[0]*32+[1]*64+[0]*32,'sparse':[int(i in (1,76,125)) for i in range(128)],'alternating':[0,1]*64,'all':[1]*128,'empty':[0]*128}.items():
        spans=oracle(x,bool)
        formats={'s':spans,'i':[i for i,v in enumerate(x) if v],'b':''.join(map(str,x)),'e':[v for ab in spans for v in ab]}
        counts={}
        for tag,val in formats.items():
            msg=compact([tag,len(x),val])
            tag,n,y=json.loads(msg)
            if tag=='b':reconstructed=list(map(int,y))
            else:
                if tag=='e':y=list(zip(y[::2],y[1::2]))
                idx=y if tag=='i' else [j for a,b in y for j in range(a,b)]
                reconstructed=[int(j in idx) for j in range(n)]
            assert reconstructed==x
            counts[tag]=cost(msg)
        wire[name]=counts
    guide='spans(xs,p=bool) returns maximal matching [start,end) runs as pairs, zero-based.'
    report={'tokenizers':[e.name for e in enc],'tiktoken':tiktoken.__version__,'python':sys.version.split()[0],'node':subprocess.check_output(['node','-v'],text=True).strip(),'tasks':rows,'totals':totals,'shared':shared,'wire':wire,'guide':guide,'guide_tokens':cost(guide)}
    print(json.dumps(report,indent=2))
if __name__=='__main__':evaluate()
