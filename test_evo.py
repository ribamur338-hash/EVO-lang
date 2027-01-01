import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import evo
ROOT=Path(__file__).resolve().parent
def run(src):
    with contextlib.redirect_stdout(io.StringIO()) as output:evo.run(src)
    return output.getvalue()
class Tests(unittest.TestCase):
    def test_examples(self):
        old=Path.cwd()
        try:
            os.chdir(ROOT)
            for path in sorted((ROOT/"examples").glob("*.evo")):
                with self.subTest(path=path.name):
                    a=run(path.read_text(encoding="utf-8"))
                    with contextlib.redirect_stdout(io.StringIO()) as b:
                        exec(compile(path.with_suffix(".py").read_text(),str(path),"exec"),{})
                    self.assertEqual(a,b.getvalue())
        finally:os.chdir(old)
    def test_control(self):
        self.assertEqual(run("x=0\nwhile x<5:\n    x++\n    if x==2:\n        continue\n    if x==4:\n        break\n    print x"),"1\n3\n")
    def test_aggregate(self):
        self.assertEqual(run("xs=[-1,2,3]\nprint xs.sum(it*it if it>0)\nprint xs.filter(it>0).map(it*2)\nprint xs.count(it>0)"),"13\n[4, 6]\n2\n")
    def test_ternary(self):
        self.assertEqual(run("print true?1:0\nprint false?1/0:7"),"1\n7\n")
    def test_range(self):
        self.assertEqual(run("for i in 2..5:\n    print i"),"2\n3\n4\n")
    def test_errors(self):
        for s in ("fn f(x)=>","if true\n    print 1","print it","const n=1","print @","x=1\n    print x","break"):
            with self.subTest(s=s),self.assertRaises(evo.EvoSyntax):evo.transpile(s)
    def test_precedence(self):
        self.assertEqual(run("print 2+3*4\nprint 2**3**2\nprint not 1==2\nprint [1,2,3][1:3]"),"14\n512\ntrue\n[2, 3]\n")
    def test_negation_alias(self):
        for op in ("not ", "!"):
            with self.subTest(op=op):
                self.assertEqual(run(f"print {op}1==2\nprint {op}true and false\nprint {op}(1==1)"),"true\nfalse\nfalse\n")
    def test_chained_comparisons(self):
        for expr in ("3<2<1","1==1!=0","1 in [1]==true","1<2 in [2]"):
            with self.subTest(expr=expr),self.assertRaisesRegex(evo.EvoSyntax,"chained comparisons"):
                evo.transpile("print "+expr)
        self.assertEqual(run("print 1<2 and 2<3\nprint (1<2)==true\nprint 1<2?3<4:false"),"true\ntrue\ntrue\n")
    def test_float_literal(self):
        self.assertEqual(run("print 1e3\nprint 1e-3"),"1000.0\n0.001\n")
        for value in ("1e999","-1e999"):
            with self.subTest(value=value),self.assertRaisesRegex(evo.EvoSyntax,"literal out of range"):
                evo.transpile("print "+value)
    def test_source_diagnostics(self):
        for source,line in (("# comment\n\nreturn 1",3),("if true:\n# no body",1),("fn f(x)=>x\n\ncontinue",3),("# comment\n  print 1",2),("if true:\n    print 1\n\nelse:\n    break",5)):
            with self.subTest(source=source),self.assertRaisesRegex(evo.EvoSyntax,rf"Line {line}:"):
                evo.transpile(source)
    def test_cli_runtime_errors(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"failure.evo"
            for source in ("print [1][5]",'print {"a":1}["b"]',"x=1\nprint x.no_such_method","print 1/0"):
                with self.subTest(source=source):
                    path.write_text(source,encoding="utf-8")
                    result=subprocess.run([sys.executable,str(ROOT/"evo.py"),"run",str(path)],capture_output=True,text=True)
                    self.assertEqual(result.returncode,1)
                    self.assertTrue(result.stderr.startswith("EVO:"),result.stderr)
                    self.assertNotIn("Traceback",result.stderr)
    def test_standalone(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"program.evo"
            output=Path(temp)/"program.py"
            source="fn square(x)=>x*x\nprint [1,2,3].sum(square(it))\nprint !1==2\nprint [1,2].group(it%2)\nprint [1,2].any(it>1)\nprint [1,2].all(it>0)\nprint [1,2].stats\nprint [1,2,1].freq\nprint [2,1].asc\nprint [1,2].desc\nprint [1,2,1].unique\nprint [1,2].find(it==2)\nprint [1]|[2]\nprint [1,2]\\[2]\nprint [1].zip([2])\nprint [[1],2].flat\nprint [1,2]@[3,4]\nprint [[1,2],[3,4]].T\nprint [1,2].shape\nprint [1,2].*3"
            path.write_text(source,encoding="utf-8")
            compiled=subprocess.run([sys.executable,str(ROOT/"evo.py"),"compile",str(path),"-o",str(output)],capture_output=True,text=True)
            self.assertEqual(compiled.returncode,0,compiled.stderr)
            result=subprocess.run([sys.executable,"-I",str(output)],cwd=temp,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stdout,run(source))
    def test_group(self):
        self.assertEqual(run('xs=["apple","pear","ant"]\nprint json.stringify(xs.group(it[0]))'), '{"a": ["apple", "ant"], "p": ["pear"]}\n')
        self.assertEqual(run('print [].group(it)\nprint [1,2,3,4].group(it%2)\nprint [[1,2],[3,4]].group(it.len)'), '{}\n{1: [1, 3], 0: [2, 4]}\n{2: [[1, 2], [3, 4]]}\n')
        self.assertEqual(run('print [[1,2],[3,4]].map(it.group(it%2))'), '[{1: [1], 0: [2]}, {1: [3], 0: [4]}]\n')
        self.assertEqual(run('calls=[]\nfn key(x):\n    calls.append(x)\n    return x%2\nprint [1,2,3].group(key(it))\nprint calls'), '{1: [1, 3], 0: [2]}\n[1, 2, 3]\n')
        with self.assertRaises(TypeError):run('print [1].group([it])')
        with self.assertRaises(KeyError):run('print [{}].group(it["missing"])')
    def test_quantifiers(self):
        self.assertEqual(run('print [1,2,3].any(it>2)\nprint [1,2,3].all(it>0)\nprint [].any(it)\nprint [].all(it)\nprint [0,1].all(it)\nprint [0,1].any(it)'), 'true\ntrue\nfalse\ntrue\nfalse\ntrue\n')
        self.assertEqual(run('print [1,0].any(1/it>0)\nprint [0,1].all(it!=0 and 1/it>0)'), 'true\nfalse\n')
        self.assertEqual(run('any=0\nall=0\nprint [[1],[0]].any(it.all(it>0))\nprint [1].all(it)'), 'true\ntrue\n')
        self.assertEqual(run('calls=[]\nfn pred(x):\n    calls.append(x)\n    return x==2\nprint [1,2,3].any(pred(it))\nprint calls\nprint [1,2,3].all(pred(it))\nprint calls'), 'true\n[1, 2]\nfalse\n[1, 2, 1]\n')
    def test_collection_syntax(self):
        for op in ("group","any","all"):
            for expr in ("", "it if true","it,it"):
                with self.subTest(op=op,expr=expr),self.assertRaises(evo.EvoSyntax):
                    evo.transpile(f"print [1].{op}({expr})")
    def test_stats(self):
        import json
        self.assertEqual(json.loads(run("print json.stringify([1,2,3,4].stats)")),{"count":4,"sum":10,"min":1,"max":4,"mean":2.5})
        self.assertEqual(json.loads(run("print json.stringify([].stats)")),{"count":0,"sum":0,"min":None,"max":None,"mean":None})
        self.assertEqual(json.loads(run("print json.stringify([-1,2,3].stats(it*2 if it>0))")),{"count":2,"sum":10,"min":4,"max":6,"mean":5})
        value=json.loads(run("print json.stringify([10000000000000000.0,1.0,-10000000000000000.0].stats)"))
        self.assertEqual(value["sum"],1.0)
        self.assertEqual(value["mean"],1/3)
        value=json.loads(run("print json.stringify([9007199254740993,1].stats)"))
        self.assertIs(type(value["sum"]),int)
        self.assertEqual(value["sum"],9007199254740994)
        for src in ('print [true].stats','print ["x"].stats','print [null].stats','print [float("nan")].stats'):
            with self.subTest(src=src),self.assertRaisesRegex(RuntimeError,"finite numbers"):
                run(src)
        with self.assertRaises(OverflowError):run("print [1e308,1e308].stats")
    def test_freq(self):
        self.assertEqual(run('print ["b","a","b"].freq'),"{'b': 2, 'a': 1}\n")
        self.assertEqual(run("print [].freq\nprint [1,2,3,4].freq(it%2)\nprint [1,2,3,4].freq(it%2 if it>1)"),"{}\n{1: 2, 0: 2}\n{0: 2, 1: 1}\n")
        self.assertEqual(run("print [[1,1],[2,2]].map(it.freq)"),"[{1: 2}, {2: 2}]\n")
        with self.assertRaises(TypeError):run("print [[1]].freq")
    def test_stats_freq_evaluate_once(self):
        for op in ("stats","freq"):
            with self.subTest(op=op):
                self.assertEqual(run(f"calls=[]\nfn f(x):\n    calls.append(x)\n    return x\nr=[0,1,2].{op}(f(it) if it>0)\nprint calls"),"[1, 2]\n")
        for op in ("stats","freq"):
            for args in ("","it,it","it if"):
                with self.subTest(op=op,args=args),self.assertRaises(evo.EvoSyntax):
                    evo.transpile(f"print [1].{op}({args})")
    def test_stats_reference(self):
        import math
        import random
        import statistics
        from evo_runtime import _evo_stats,_evo_freq
        rng=random.Random(123)
        for size in (1,5,50,100):
            xs=[rng.uniform(-1e10,1e10) for _ in range(size)]
            actual=_evo_stats(iter(xs))
            self.assertEqual(actual["sum"],math.fsum(xs))
            self.assertEqual(actual["mean"],statistics.mean(xs))
            self.assertEqual((actual["min"],actual["max"],actual["count"]),(min(xs),max(xs),size))
        self.assertEqual(_evo_freq(iter("baba")),{"b":2,"a":2})
    def test_order(self):
        self.assertEqual(run('xs=[3,1,3,2]\nprint xs.asc\nprint xs.desc\nprint xs\nprint [].asc\nprint [].desc'), '[1, 2, 3, 3]\n[3, 3, 2, 1]\n[3, 1, 3, 2]\n[]\n[]\n')
        rows='rows=[["b",2],["a",1],["c",1],["d",2]]\n'
        self.assertEqual(run(rows+'print rows.asc(it[1])\nprint rows.desc(it[1])'), "[['a', 1], ['c', 1], ['b', 2], ['d', 2]]\n[['b', 2], ['d', 2], ['a', 1], ['c', 1]]\n")
        self.assertEqual(run('print ["b","a","aa"].asc\nprint [[2,1],[4,3]].map(it.asc)'), "['a', 'aa', 'b']\n[[1, 2], [3, 4]]\n")
        with self.assertRaises(TypeError):run('print [1,"a"].asc')
    def test_unique(self):
        self.assertEqual(run('print [3,1,3,2,1].unique\nprint [].unique'), '[3, 1, 2]\n[]\n')
        self.assertEqual(run('rows=[["b",2],["a",1],["c",1],["d",2]]\nprint rows.unique(it[1])'), "[['b', 2], ['a', 1]]\n")
        self.assertEqual(run('print [true,1,0,false].unique'), '[True, 0]\n')
        with self.assertRaises(TypeError):run('print [[1],[1]].unique')
    def test_find(self):
        self.assertEqual(run('print [3,1,2].find(it>1)\nprint [1,2].find(it>5)\nprint [].find(it)\nprint [0,1].find(it==0)\nprint [false,true].find(not it)'), '3\nnull\nnull\n0\nfalse\n')
        self.assertEqual(run('calls=[]\nfn pred(x):\n    calls.append(x)\n    return x==2\nprint [1,2,3].find(pred(it))\nprint calls'), '2\n[1, 2]\n')
        self.assertEqual(run('print [1,0].find(1/it>0)'), '1\n')
    def test_order_unique_keys_once(self):
        for op in ("asc","desc","unique"):
            with self.subTest(op=op):
                self.assertEqual(run(f"calls=[]\nfn key(x):\n    calls.append(x)\n    return x%2\nr=[3,1,2,4].{op}(key(it))\nprint calls"),"[3, 1, 2, 4]\n")
        for op in ("asc","desc","unique","find"):
            for args in ("","it,it","it if true"):
                with self.subTest(op=op,args=args),self.assertRaises(evo.EvoSyntax):
                    evo.transpile(f"print [1].{op}({args})")
    def test_collection_reference(self):
        import random
        from evo_runtime import _evo_order,_evo_unique,_evo_find
        rng=random.Random(741)
        for size in (0,1,7,100):
            xs=[(rng.randrange(5),i) for i in range(size)]
            for descending in (False,True):
                self.assertEqual(_evo_order(((x[0],x) for x in xs),descending,True), sorted(xs,key=lambda x:x[0],reverse=descending))
            expected=[]
            for x in xs:
                if not any(y[0]==x[0] for y in expected):expected.append(x)
            self.assertEqual(_evo_unique(((x[0],x) for x in xs),True),expected)
            self.assertEqual(_evo_find(x for x in xs if x[0]==3),next((x for x in xs if x[0]==3),None))
    def test_set_operations(self):
        self.assertEqual(run('a=[3,1,1,2]\nb=[1,4,3]\nprint a|b\nprint a&b\nprint a\\b\nprint a^b\nprint a\nprint b'), '[3, 1, 2, 4]\n[3, 1]\n[2]\n[2, 4]\n[3, 1, 1, 2]\n[1, 4, 3]\n')
        self.assertEqual(run('print []|[2,2,1]\nprint [5,4,3,2,1]&[1,4]\nprint [2,2,1]\\[]\nprint []^[]'), '[2, 1]\n[4, 1]\n[2, 1]\n[]\n')
        self.assertEqual(run('print [true,1]|[false,0]\nprint (1..4)&[3,1]\nprint "aba"|"bc"'), "[True, False]\n[1, 3]\n['a', 'b', 'c']\n")
        for op in ("|","&","\\","^"):
            for data in ("1","[[1]]"):
                with self.subTest(op=op,data=data),self.assertRaises(TypeError):
                    run(f"print []{op}{data}")
    def test_set_precedence(self):
        self.assertEqual(run('print [1]|[2]&[3]\nprint ([1]|[2])&[2,3]\nprint [1,2]^[2,3]&[3]\nprint [1,2]\\[2]|[3]\nprint [1]|[2]==[1,2]\nprint 5-2'), '[1]\n[2]\n[1, 2, 3]\n[1, 3]\ntrue\n3\n')
    def test_zip_flat(self):
        self.assertEqual(run('print [1,2,3].zip(["a","b"])\nprint [].zip([1])\nprint [1].zip([])\nprint [[1,[2]],3,[]].flat\nprint [["a","b"],"cd",["e"]].flat\nprint [].flat'), "[[1, 'a'], [2, 'b']]\n[]\n[]\n[1, [2], 3]\n['a', 'b', 'cd', 'e']\n[]\n")
        self.assertEqual(run('print [[1,2],[3,4]].map(it.zip(it))\nprint [[1],[2,3]].flat.sum'), '[[[1, 1], [2, 2]], [[3, 3], [4, 4]]]\n6\n')
        for args in ("","[1],[2]","it"):
            with self.subTest(args=args),self.assertRaises(evo.EvoSyntax):
                evo.transpile(f"print [1].zip({args})")
    def test_set_reference(self):
        import random
        from evo_runtime import _evo_setop,_evo_zip,_evo_flat
        rng=random.Random(651)
        for size in (0,1,7,100):
            a=[rng.randrange(10) for _ in range(size)]
            b=[rng.randrange(10) for _ in range(size+3)]
            u=list(dict.fromkeys(a+b))
            expected={"union":u,"intersection":[x for x in u if x in a and x in b],
                "difference":[x for x in u if x in a and x not in b],
                "symmetric":[x for x in u if (x in a)!=(x in b)]}
            for op,value in expected.items():self.assertEqual(_evo_setop(iter(a),iter(b),op),value)
            self.assertEqual(_evo_zip(iter(a),iter(b)),[list(x) for x in zip(a,b)])
        self.assertEqual(_evo_flat(iter([[1],2,[[3]],[]])),[1,2,[3]])
    def test_matmul(self):
        self.assertEqual(run('print [1,2,3]@[4,5,6]\nprint [[1,2],[3,4]]@[5,6]\nprint [1,2]@[[3,4],[5,6]]\nprint [[1,2],[3,4]]@[[2,0],[1,2]]'), '32\n[17, 39]\n[13, 16]\n[[4, 4], [10, 8]]\n')
        self.assertEqual(run('print []@[]\nprint [[],[]]@[]\nprint [[1,2]]@[[],[]]\nprint [1,2]@[[],[]]'), '0\n[0, 0]\n[[]]\n[]\n')
        self.assertEqual(run('print [9007199254740993]@[2]\nprint [1e16,1.0,-1e16]@[1,1,1]\nprint 1+([1,2]@[3,4])*2'), '18014398509481986\n1.0\n23\n')
        for src in ('print [1]@[1,2]','print [[1],[2,3]]@[1]','print 1@[2]','print [true]@[1]','print [float("inf")]@[1]','print [1e308]@[1e308]'):
            with self.subTest(src=src),self.assertRaises((RuntimeError,OverflowError)):
                run(src)
    def test_transpose_shape(self):
        self.assertEqual(run('print [[1,2,3],[4,5,6]].T\nprint [1,2].T\nprint [[1,2,3],[4,5,6]].shape\nprint [[],[]].shape\nprint [].shape\nprint 3.shape'), '[[1, 4], [2, 5], [3, 6]]\n[1, 2]\n[2, 3]\n[2, 0]\n[0]\n[]\n')
        self.assertEqual(run('a=[[1,2],[3,4]]\nprint a.T.T\nprint a'), '[[1, 2], [3, 4]]\n[[1, 2], [3, 4]]\n')
        for src in ('print [[],[]].T','print [[1],[2,3]].shape','print [[[1]]].shape','print [1,[2]].shape'):
            with self.subTest(src=src),self.assertRaises(RuntimeError):run(src)
    def test_elementwise(self):
        self.assertEqual(run('print [1,2].*[3,4]\nprint [[1,2],[3,4]].*[[2,0],[1,2]]\nprint [[1,2],[3,4]].*2\nprint 2.*[1,2]\nprint [1,2]*2\nprint 2.*3\nprint [].*2'), '[3, 8]\n[[2, 0], [3, 8]]\n[[2, 4], [6, 8]]\n[2, 4]\n[1, 2, 1, 2]\n6\n[]\n')
        for src in ('print [1,2].*[1]','print [[1,2]].*[1,2]','print [true].*2','print [1e308].*1e308'):
            with self.subTest(src=src),self.assertRaises((RuntimeError,OverflowError)):run(src)
    def test_matrix_reference(self):
        import random
        from evo_runtime import _evo_matmul,_evo_mul,_evo_transpose
        rng=random.Random(338)
        for m,k,n in ((1,1,1),(2,3,4),(5,2,3)):
            a=[[rng.randrange(-9,10) for _ in range(k)] for _ in range(m)]
            b=[[rng.randrange(-9,10) for _ in range(n)] for _ in range(k)]
            expected=[[sum(a[i][r]*b[r][j] for r in range(k)) for j in range(n)] for i in range(m)]
            self.assertEqual(_evo_matmul(a,b),expected)
            self.assertEqual(_evo_transpose(_evo_transpose(a)),a)
            self.assertEqual(_evo_mul(a,2),[[2*x for x in r] for r in a])
        with self.assertRaises(RuntimeError):_evo_matmul([[1,2]],[[1,2]])
    def test_regex(self):
        self.assertEqual(run('print "abc123"~"[0-9]+"\nprint not ("abc"~"[0-9]+")\nprint "x"~"x" and true\nprint rx.scan("a12 b34","([0-9]+)")\nprint rx.scan("ab","")\nprint rx.scan("abc","[0-9]+")'), "true\ntrue\ntrue\n['12', '34']\n['', '', '']\n[]\n")
        self.assertEqual(run('print rx.replace("a12 b34","[0-9]+","$1")\nprint rx.replace("abc","[0-9]+","#")'), 'a$1 b$1\nabc\n')
        for s in ('print "a"~"["','print rx.scan("a","[")','print rx.replace("a","[","x")','print 1~"1"','print rx.replace("a","a",1)'):
            with self.subTest(s=s),self.assertRaises(RuntimeError):run(s)
        with self.assertRaises(evo.EvoSyntax):evo.transpile('print "a"~"a"==true')
    def test_csv_parse(self):
        import json
        self.assertEqual(json.loads(run('print json.stringify(csv.parse("name,age\\nAna,25\\nLuis,30"))')), [{"name":"Ana","age":"25"},{"name":"Luis","age":"30"}])
        from evo_runtime import csv
        self.assertEqual(csv.parse('\ufeffname;note\r\nAna;"a; b\r\nc"\r\nLuis;"say ""hi"""\r\n',";"),[{"name":"Ana","note":"a; b\r\nc"},{"name":"Luis","note":'say "hi"'}])
        self.assertEqual(csv.parse("name,age\r\n\r\n"),[])
        self.assertEqual(csv.parse(""),[])
        self.assertEqual(csv.parse('a\r\n""\r\n'),[{"a":""}])
        for malformed in ('a,a\n1,2','a,\n1,2','a,b\n1','a\n1,2','a\n"unterminated'):
            with self.subTest(malformed=malformed),self.assertRaises(RuntimeError):csv.parse(malformed)
        for sep in ('','xx','"','\n','\0'):
            with self.subTest(sep=sep),self.assertRaises(RuntimeError):csv.parse('a,b',sep)
    def test_csv_stringify(self):
        from evo_runtime import csv
        rows=[{"name":"Ana","note":'x,y\r\nz'},{"name":"Luis","note":'say "hi"'}]
        self.assertEqual(csv.stringify(rows),'name,note\r\nAna,"x,y\r\nz"\r\nLuis,"say ""hi"""\r\n')
        self.assertEqual(csv.parse(csv.stringify(rows)),rows)
        self.assertEqual(csv.stringify([],["name","age"],";"),"name;age\r\n")
        self.assertEqual(csv.stringify([]),"")
        self.assertEqual(csv.parse(csv.stringify([{"a":1,"b":True,"c":None,"d":1.5}])),[{"a":"1","b":"true","c":"","d":"1.5"}])
        for rows,cols in (([{"a":1},{"b":2}],None),([{"a":[] }],None),([{"a":1}],["a","a"]),([{"a":1}],["b"])):
            with self.subTest(rows=rows,cols=cols),self.assertRaises(RuntimeError):csv.stringify(rows,cols)
    def test_csv_files(self):
        from evo_runtime import csv
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"rows.csv"
            rows=[{"name":"Álvaro","note":"x\ry\r\nz"}]
            csv.write(path,rows)
            self.assertEqual(csv.read(path),rows)
            before=path.read_bytes()
            with self.assertRaises(RuntimeError):csv.write(path,[{"x":[]}])
            self.assertEqual(path.read_bytes(),before)
            path.write_bytes(b"\xef\xbb\xbf"+before)
            self.assertEqual(csv.read(path),rows)
    def test_text_standalone(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"program.evo"
            output=Path(temp)/"program.py"
            source='rows=csv.parse("a\\n1")\nprint rows\nprint "a1"~"[0-9]+"\nprint rx.scan("a1","[0-9]+")\nprint json.stringify(csv.stringify(rows))'
            path.write_text(source,encoding="utf-8")
            compiled=subprocess.run([sys.executable,str(ROOT/"evo.py"),"compile",str(path),"-o",str(output)],capture_output=True,text=True)
            self.assertEqual(compiled.returncode,0,compiled.stderr)
            result=subprocess.run([sys.executable,"-I",str(output)],cwd=temp,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stdout,run(source))
            for invalid in ('print "a"~"["','print csv.parse("a,b\\n1")'):
                path.write_text(invalid,encoding="utf-8")
                result=subprocess.run([sys.executable,str(ROOT/"evo.py"),"run",str(path)],capture_output=True,text=True)
                self.assertEqual(result.returncode,1)
                self.assertTrue(result.stderr.startswith("EVO:"),result.stderr)
                self.assertNotIn("Traceback",result.stderr)
    def test_recover(self):
        self.assertEqual(run('print int("bad")!?0\nprint int("12")!?(1/0)\nprint null!?5\nprint false!?5\nprint 0!?5\nprint int("bad")!?1+2\nprint int("x")!?int("y")!?7\nprint ["1","bad","2"].map(int(it)!?0)'), '0\n12\nnull\nfalse\n0\n3\n7\n[1, 0, 2]\n')
        self.assertEqual(run('calls=[]\nfn f():\n    calls.append(1)\n    return 3\nprint f()!?f()\nprint calls'), '3\n[1]\n')
        with self.assertRaises(ZeroDivisionError):run('print int("bad")!?(1/0)')
        from evo_runtime import _evo_recover
        def stop():raise SystemExit(4)
        with self.assertRaises(SystemExit):_evo_recover(stop,lambda:0)
    def test_try_catch_finally(self):
        self.assertEqual(run('try:\n    raise "bad"\ncatch e:\n    print e\nfinally:\n    print "done"\nprint e'), 'bad\ndone\nbad\n')
        self.assertEqual(run('try:\n    print 1\ncatch:\n    print 2\nfinally:\n    print 3'), '1\n3\n')
        self.assertEqual(run('fn f():\n    try:\n        return 2\n    finally:\n        print "cleanup"\nprint f()'), 'cleanup\n2\n')
        with self.assertRaises(ValueError):run('try:\n    int("bad")\nfinally:\n    x=1')
        with self.assertRaises(ZeroDivisionError):run('try:\n    raise "bad"\ncatch:\n    print 1/0')
    def test_assert_and_throws(self):
        from evo_runtime import EvoAssertion
        self.assertEqual(run('assert true, 1/0\nthrows 1/0\nthrows int("x")\nprint 9'), '9\n')
        with self.assertRaisesRegex(EvoAssertion,'Line 2: assertion failed: mismatch'):
            run('# comment\nassert 1==2,"mismatch"')
        with self.assertRaisesRegex(EvoAssertion,'expected an error'):
            run('throws 1+2')
    def test_native_test_runner(self):
        source='fn double(x)=>x*2\ntest good:\n    assert double(2)==4\ntest bad:\n    assert false,"broken"\ntest later:\n    throws 1/0'
        self.assertEqual(run(source),'')
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(evo.run_tests(source),1)
        self.assertEqual(out.getvalue(),'PASS good\nFAIL bad: Line 5: assertion failed: broken\nPASS later\n2/3 tests passed.\n')
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(evo.run_tests('test ok:\n    assert true'),0)
        self.assertIn('1/1 tests passed.',out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(evo.run_tests('x=1'),1)
        self.assertIn('No EVO tests found.',out.getvalue())
    def test_reliability_syntax(self):
        for source in ('try:\n    print 1','catch:\n    print 1','finally:\n    print 1','try:\n    print 1\ncatch:\n    print 2\ncatch:\n    print 3','try:\n    print 1\ncatch a b:\n    print 2','if true:\n    test nested:\n        assert true','test a:\n    assert true\ntest a:\n    assert true','test a:\n    print @','assert','assert true,1,2','throws'):
            with self.subTest(source=source),self.assertRaises(evo.EvoSyntax):evo.transpile(source)
    def test_reliability_cli(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"program.evo"
            output=Path(temp)/"program.py"
            source='fn safe(x)=>int(x)!?0\nprint safe("bad")\ntest bad:\n    assert false'
            path.write_text(source,encoding="utf-8")
            check=subprocess.run([sys.executable,str(ROOT/"evo.py"),"check",str(path)],capture_output=True,text=True)
            self.assertEqual(check.returncode,0,check.stderr)
            test=subprocess.run([sys.executable,str(ROOT/"evo.py"),"test",str(path)],capture_output=True,text=True)
            self.assertEqual(test.returncode,1)
            self.assertIn("FAIL bad: Line 4:",test.stdout)
            compiled=subprocess.run([sys.executable,str(ROOT/"evo.py"),"compile",str(path),"-o",str(output)],capture_output=True,text=True)
            self.assertEqual(compiled.returncode,0,compiled.stderr)
            result=subprocess.run([sys.executable,"-I",str(output)],cwd=temp,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stdout,"0\n")
            path.write_text('# comment\nfn bad():\n    print 1/0\n\nbad()',encoding="utf-8")
            result=subprocess.run([sys.executable,str(ROOT/"evo.py"),"run",str(path)],capture_output=True,text=True)
            self.assertEqual(result.returncode,1)
            self.assertIn("EVO: Line 3: division by zero",result.stderr)
            self.assertNotIn("Traceback",result.stderr)
    def test_indexed_writes(self):
        self.assertEqual(run('xs=[1,2]\nxs[0]++\nxs[-1]*=3\nxs[1]--\nm={"a":xs}\nm["a"][0]+=4\nm["b"]=8\nprint json.stringify(m)'), '{"a": [6, 5], "b": 8}\n')
        self.assertEqual(run('calls=[]\nfn idx():\n    calls.append(0)\n    return 0\nxs=[2]\nxs[idx()]+=3\nprint xs\nprint calls'), '[5]\n[0]\n')
        for src in ('xs[0:1]=[]','f()[0]=1','x.y=1','xs[0]++2','xs[]=2'):
            with self.subTest(src=src),self.assertRaises(evo.EvoSyntax):evo.transpile(src)
        with self.assertRaises(IndexError):run('xs=[]\nxs[0]=1')
        with self.assertRaises(KeyError):run('m={}\nm["a"]++')
    def module_command(self,root,command,*args):
        return subprocess.run([sys.executable,str(ROOT/'evo.py'),command,str(root/'main.evo'),*args],cwd=root,capture_output=True,text=True)
    def test_local_modules(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'shared.evo').write_text('print "loaded"\n_private=4\ndata=[1]\nfn twice(x)=>x*2\nfn sum(x)=>x+7')
            (root/'middle.evo').write_text('import shared as s\nfn f(x)=>s.twice(x)')
            (root/'main.evo').write_text('import middle\nimport shared as a\nimport shared as b\na.data.append(3)\nprint middle.f(5)\nprint b.data\nprint a["sum"](2)\nprint a._private!?0\nprint middle.s!?0')
            check=self.module_command(root,'check')
            self.assertEqual(check.stdout,'Valid EVO syntax\n')
            result=self.module_command(root,'run')
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stdout,'loaded\n10\n[1, 3]\n9\n0\n0\n')
            output=root/'standalone.py'
            result=self.module_command(root,'compile','-o',str(output))
            self.assertEqual(result.returncode,0,result.stderr)
            for path in root.glob('*.evo'):path.unlink()
            result=subprocess.run([sys.executable,'-I',str(output)],cwd=root,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stdout,'loaded\n10\n[1, 3]\n9\n0\n0\n')
    def test_module_errors(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            main=root/'main.evo';module=root/'helper.evo'
            main.write_text('import helper\nprint helper.f()')
            self.assertIn('cannot read local module helper.evo',self.module_command(root,'check').stderr)
            module.write_text('import main')
            self.assertIn('circular import',self.module_command(root,'check').stderr)
            module.write_text('print @')
            self.assertIn('helper.evo: Line 1',self.module_command(root,'check').stderr)
            module.write_text('# comment\nfn f()=>1/0')
            self.assertIn('helper.evo: Line 2: division by zero',self.module_command(root,'run').stderr)
            module.write_text('fn f()=>2')
            main.write_text('import helper\nprint 1/0')
            self.assertIn('EVO: Line 2: division by zero',self.module_command(root,'run').stderr)
            main.write_text('if true:\n    import helper')
            self.assertIn('top level',self.module_command(root,'check').stderr)
    def test_math_alias(self):
        self.assertEqual(run('import math as m\nprint m.sqrt(9)'), '3.0\n')
    def test_arrow_functions(self):
        self.assertEqual(run('fn apply(f,x)=>f(x)\nprint apply(x=>x*2,3)\nf=(a,b)=>a-b\nprint f(8,3)\ng=()=>7\nprint g()\nprint (x=>x+1)(5)'), '6\n5\n7\n6\n')
        self.assertEqual(run('fn maker(n)=>x=>x+n\nf=maker(3)\nprint f(4)\nprint [1,2].map(f(it))\nprint (x=>x>0?1:0)(-2)\nprint (x=>y=>x*y)(3)(4)'), '7\n[4, 5]\n0\n12\n')
        self.assertEqual(run('fs=[x=>x+1,x=>x*2]\nprint fs[0](5)\nprint fs[1](5)\nm={"f":x=>x+2}\nprint m["f"](3)'), '6\n10\n5\n')
    def test_default_parameters(self):
        self.assertEqual(run('fn f(a,b=abs(-3),c=2)=>a+b*c\nprint f(1)\nprint f(1,4)\nprint f(1,4,5)\nfn g(x=[1,2]):\n    return x.len\nprint g()'), '7\n9\n21\n2\n')
        self.assertEqual(run('calls=[]\nfn make():\n    calls.append(1)\n    return 3\nfn f(x=make())=>x\nprint f()\nprint f(9)\nprint f()\nprint calls'), '3\n9\n3\n[1]\n')
        self.assertEqual(run('fn apply(f=x=>x+1)=>f(5)\nprint apply()\nfn push(xs=[]):\n    xs.append(1)\n    return xs.len\nprint push()\nprint push()'), '6\n1\n2\n')
        with self.assertRaises(TypeError):run('fn f(x=1)=>x\nf(1,2)')
    def test_invalid_function_syntax(self):
        for src in ('fn f(a=1,b)=>a','fn f(a,a=2)=>a','fn f(a=)=>a','fn f(a,,b)=>a','fn f(a=1+)=>a','x=(a,a)=>a','x=(a=1)=>a','x=it=>it','x=(1)=>1','x=a=>','x=1+a=>a','x=(a,b=>a'):
            with self.subTest(src=src),self.assertRaises(evo.EvoSyntax):evo.transpile(src)
    def test_fold_partition(self):
        self.assertEqual(run('print fold(1..5,1,(a,x)=>a*x)\nprint fold([],9,(a,x)=>a+x)\nprint fold([1,2,3],0,(a,x)=>a-x)\nprint partition([1,2,3,4],x=>x%2==0)\nprint partition([],x=>true)'), '24\n9\n-6\n[[2, 4], [1, 3]]\n[[], []]\n')
        self.assertEqual(run('calls=[]\nfn pred(x):\n    calls.append(x)\n    return x>0\nprint partition([1,-1,0],pred)\nprint calls'), '[[1], [-1, 0]]\n[1, -1, 0]\n')
        for src in ('fold([],0,5)','partition([],null)','fold([1],0,(a,x)=>1/0)','partition([1],x=>1/0)'):
            with self.subTest(src=src),self.assertRaises(Exception):run(src)
    def test_chunks_clamp(self):
        self.assertEqual(run('print chunks(0..5,2)\nprint chunks([],2)\nprint chunks("abc",2)\nprint chunks([1,2],8)\nprint [ -3,4,20 ].map(clamp(it,0,10))'), "[[0, 1], [2, 3], [4]]\n[]\n[['a', 'b'], ['c']]\n[[1, 2]]\n[0, 4, 10]\n")
        for src in ('chunks([],0)','chunks([],-1)','chunks([],true)','chunks([],2.0)','clamp(0,3,2)','clamp(true,0,1)','clamp("x",0,1)','clamp(float("inf"),0,1)'):
            with self.subTest(src=src),self.assertRaises(RuntimeError):run(src)
    def test_function_standalone(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'lib.evo').write_text('fn scale(n=2)=>x=>x*n')
            (root/'main.evo').write_text('import lib\nprint fold([1,2,3].map(lib.scale()(it)),0,(a,x)=>a+x)')
            output=root/'standalone.py'
            result=self.module_command(root,'compile','-o',str(output))
            self.assertEqual(result.returncode,0,result.stderr)
            for path in root.glob('*.evo'):path.unlink()
            result=subprocess.run([sys.executable,'-I',str(output)],cwd=root,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stdout,'12\n')
    def test_typed_functions(self):
        self.assertEqual(run('fn int add(int x,int y=2)=>x+y\nprint add(4)\nprint add(4,5)\nfn num scale(num x)=>x*2\nprint scale(2.5)\nfn fn make(int n)=>x=>x*n\nprint make(3)(4)'), '6\n9\n5.0\n12\n')
        self.assertEqual(run('fn list a(list x)=>x\nprint a([1])\nfn map b(map x)=>x\nprint b({"x":2})\nfn bool c(bool x)=>x\nprint c(true)\nfn null d():\n    return\nprint d()\nfn any e(any x)=>x\nprint e("ok")'), "[1]\n{'x': 2}\ntrue\nnull\nok\n")
        for src in ('fn int f(int x)=>x\nf(true)','fn str f(x)=>x\nf(2)','fn float f(float x)=>x\nf(2)','fn num f(num x)=>x\nf(false)','fn int f(int x="bad")=>x\nf()','fn int f():\n    x=1\nf()','fn fn f()=>1\nf()'):
            with self.subTest(src=src),self.assertRaises(TypeError):run(src)
        self.assertEqual(run('fn int f(int x)=>x\ng=f\nprint g("bad")!?7'), '7\n')
    def test_typed_syntax(self):
        for src in ('fn unknown f(x)=>x','fn f(unknown x)=>x','fn f(int x,int x)=>x','fn f(int x=1,int y)=>x','fn f(int)=>int','f=(int x)=>x'):
            if src=='fn f(int)=>int':
                evo.transpile(src) # existing identifier remains legal
            else:
                with self.subTest(src=src),self.assertRaises(evo.EvoSyntax):evo.transpile(src)
    def test_static_diagnostics(self):
        source='fn int add(int a,int b=2)=>a+b\nx="hello"\nprint add(x)\nprint add()\nfn str bad()=>3\nfn test_default(int x="bad")=>x\nprint 1+"x"'
        errors=evo.lint_source(source)
        self.assertEqual([(x['line'],x['code']) for x in errors],[(3,'E101'),(4,'E102'),(5,'E103'),(6,'E104'),(7,'E105')])
        self.assertIn('expected int, got str',errors[0]['message'])
        self.assertEqual(evo.lint_source('fn int f(int x)=>x\na=2+3\nprint f(a)\nprint f("bad")!?0\nthrows f("bad")\nfn int never():\n    raise "bad"'),[])
        self.assertEqual(evo.lint_source('fn int f(int x)=>x\na="bad"\nif true:\n    a=1\nprint f(a)'),[])
        self.assertEqual(evo.lint_source('fn num f(num a)=>a\nfn int g(int a)=>a\nprint g(f(1))'),[])
        self.assertEqual(evo.lint_source('fn int f():\n    x=1')[0]['code'],'E103')
    def test_lint_cli_modules(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'lib.evo').write_text('fn int f(int x)=>x\nprint f("bad")')
            (root/'main.evo').write_text('import lib\nprint "must not run"')
            result=self.module_command(root,'lint','--json')
            self.assertEqual(result.returncode,1,result.stderr)
            errors=json.loads(result.stdout)
            self.assertEqual([(x['file'],x['line'],x['code']) for x in errors],[('lib.evo',2,'E101')])
            self.assertEqual(self.module_command(root,'check').returncode,0)
    def test_typed_standalone(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            (root/'lib.evo').write_text('fn int twice(int x)=>x*2')
            (root/'main.evo').write_text('import lib\nprint lib.twice(3)\nprint lib.twice(false)!?9')
            output=root/'standalone.py'
            result=self.module_command(root,'compile','-o',str(output))
            self.assertEqual(result.returncode,0,result.stderr)
            for path in root.glob('*.evo'):path.unlink()
            result=subprocess.run([sys.executable,'-I',str(output)],cwd=root,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stdout,'6\n9\n')
    def test_literal_optimization(self):
        source='print true?1:1/0\nprint false and 1/0\nprint true or 1/0\nprint true and 5\nprint false or 7'
        self.assertEqual(run(source),'1\nfalse\ntrue\n5\n7\n')
        generated=evo.transpile(source)
        self.assertNotIn('1 / 0',generated)
        self.assertEqual(run('calls=[]\nfn f():\n    calls.append(1)\n    return 3\nprint true?f():f()\nprint calls'), '3\n[1]\n')
    def test_cross_module_types(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);main=root/'main.evo'
            (root/'base.evo').write_text('fn int twice(int x)=>x*2\nrate=2\n_private=4')
            (root/'middle.evo').write_text('import base as b\nfn int calc(int x)=>b.twice(x)\nfn str bad()=>b.twice(1)')
            source='import middle as m\nimport base as b\nfn int take(int x)=>x\nprint m.calc("bad")\nprint m.calc()\nprint b["twice"](false)\nprint take(b.rate)\nprint b._private'
            errors=evo.lint_source(source,main)
            self.assertEqual([(x['line'],x['code']) for x in errors if x['file']==str(main)],[(4,'E101'),(5,'E102'),(6,'E101'),(8,'E106')])
            self.assertEqual([(x['line'],x['code']) for x in errors if x['file']=='middle.evo'],[(3,'E103')])
            # A stable module alias is visible inside a function; a rebinding
            # or local shadow prevents that speculative global inference.
            for src in ('import base as b\nfn f(b)=>b.twice("bad")',
                        'import base as b\nfn f()=>b.twice("bad")\nb=1',
                        'import base as b\nfn f():\n    b=1\n    return b.twice("bad")'):
                self.assertEqual(evo.lint_source(src,main),[])
            self.assertEqual(evo.lint_source('import base as b\nfn f()=>b.twice("bad")',main)[0]['code'],'E101')
    def test_module_repair_preview_apply(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);main=root/'main.evo'
            (root/'lib.evo').write_text('fn int total(int x)=>x*2')
            before=b'\xef\xbb\xbfimport lib as p\r\nprint p.ttoal(3) # p.ttoal\r\nprint "p.ttoal"\r\n'
            main.write_bytes(before)
            report=self.module_command(root,'lint','--json')
            issue=json.loads(report.stdout)[0]
            self.assertEqual(issue['code'],'E106')
            self.assertEqual(issue['edit'],{'receiver':'p','old':'ttoal','new':'total'})
            preview=self.module_command(root,'fix')
            self.assertEqual(preview.returncode,0,preview.stderr)
            self.assertIn('print p.total(3) # p.ttoal',preview.stdout)
            self.assertEqual(main.read_bytes(),before)
            applied=self.module_command(root,'fix','--apply')
            self.assertEqual(applied.returncode,0,applied.stderr)
            self.assertEqual(main.read_bytes(),before.replace(b'print p.ttoal(3)',b'print p.total(3)'))
            self.assertEqual(self.module_command(root,'run').stdout,'6\np.ttoal\n')
            self.assertEqual(self.module_command(root,'lint').returncode,0)
    def test_repair_rejects_ambiguous_or_new_errors(self):
        import evo_repair
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);main=root/'main.evo'
            (root/'lib.evo').write_text('fn int total(int x)=>x*2\nfn int teat(int x)=>x\nfn int tent(int x)=>x\nfn int sum(int x)=>x')
            for source in ('import lib as p\nprint p.ttoal("bad")',
                           'import lib as p\nprint p.text(2)',
                           'import lib as p\nprint p.ttoal(2),p.ttoal(3)',
                           'import lib as p\nprint p["ttoal"](2)',
                           'import lib as p\nprint p.sums(2)'):
                with self.subTest(source=source):
                    result=evo_repair.plan(source,main)
                    self.assertEqual(result['source'],source)
                    self.assertFalse(result['accepted'])
                    self.assertTrue(result['remaining'])
            # Dependency repairs require explicit selection of that file.
            (root/'middle.evo').write_text('import lib as p\nprint p.ttoal(1)')
            source='import middle'
            self.assertFalse(evo_repair.plan(source,main)['accepted'])
    def test_repair_multiple_lines_and_no_execution(self):
        import evo_repair
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);main=root/'main.evo'
            (root/'lib.evo').write_text('fn int total(int x)=>x*2\nprint "not executed"')
            source='import lib as p\nprint p.totla(1)\nprint p.totl(2)'
            with contextlib.redirect_stdout(io.StringIO()) as out:
                result=evo_repair.plan(source,main)
            self.assertEqual(out.getvalue(),'')
            self.assertEqual(len(result['accepted']),2)
            self.assertEqual(result['remaining'],[])
            self.assertEqual(result['source'],'import lib as p\nprint p.total(1)\nprint p.total(2)')
    def test_data_profile_computation(self):
        sources=[
            'fn int twice(int x)=>x*2\nprint twice(3)',
            'xs=[1,2,3]\nxs[0]++\nprint xs.map(it*2)\nprint xs.group(it%2)\nprint xs.asc(it)',
            'print fold([1,2,3],0,(a,x)=>a+x)\nprint chunks([1,2,3],2)\nprint [1,2]@[3,4]',
            'print json.stringify(json.parse("[1,2]"))\nprint csv.parse("x\\n1")\nprint rx.scan("x1","[0-9]")',
            'try:\n    raise "bad"\ncatch e:\n    print e\nfinally:\n    print "done"\nprint int("bad")!?0',
            'fn f(x):\n    for i in x:\n        if i==2:\n            continue\n        print i\nf(4)',
            'xs=[]\nxs.append(1)\nprint xs\nprint "a,b".split(",")'
        ]
        for source in sources:
            with self.subTest(source=source):
                self.assertEqual(evo.audit_source(source),[])
                with contextlib.redirect_stdout(io.StringIO()) as out:evo.run(source,profile='data')
                self.assertEqual(out.getvalue(),run(source))
    def test_data_profile_rejections(self):
        from evo_policy import PolicyError
        cases=[
            ('import missing','P101'),('import math','P101'),
            ('print open("x")','P102'),('print Path("x")','P102'),
            ('print eval("1")','P102'),('print globals()','P102'),
            ('print getattr(json,"read")','P102'),('write_text("x","y")','P102'),
            ('print json.read("x")','P103'),('csv.write("x",[])','P103'),
            ('j=json\nprint j.read("x")','P103'),('print "{}".format(1)','P103'),
        ]
        for source,code in cases:
            with self.subTest(source=source):
                issues=evo.audit_source(source)
                self.assertIn(code,[d['code'] for d in issues])
                with self.assertRaises(PolicyError):evo.run(source,profile='data')
        # A name bound in another scope cannot fall back to a host builtin.
        source='fn f(open)=>open\nprint open("missing")'
        self.assertEqual(evo.audit_source(source),[])
        with self.assertRaises(NameError):evo.run(source,profile='data')
    def test_data_profile_cli_preflight(self):
        import json
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);main=root/'main.evo';marker=root/'marker.txt'
            main.write_text('print "not executed"\nwrite_text("marker.txt","bad")')
            report=self.module_command(root,'audit','--json')
            self.assertEqual(report.returncode,1)
            self.assertEqual(json.loads(report.stdout)[0]['code'],'P102')
            result=self.module_command(root,'run','--profile','data')
            self.assertEqual(result.returncode,1)
            self.assertEqual(result.stdout,'')
            self.assertFalse(marker.exists())
            main.write_text('test good:\n    assert [1,2].sum==3')
            result=self.module_command(root,'test','--profile','data')
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn('1/1 tests passed.',result.stdout)
    def test_spec_and_guide(self):
        import json
        from evo_spec import manifest
        from evo_policy import BUILTINS
        spec=manifest()
        self.assertEqual(spec['expressions']['binary_binding_power'],evo.OPS)
        self.assertEqual(set(spec['types']),evo.TYPES)
        self.assertEqual(set(spec['assignment_operators']),evo.ASSIGNMENTS)
        self.assertEqual(set(spec['data_profile']['builtins']),BUILTINS)
        self.assertTrue((ROOT/spec['grammar']).is_file())
        for cmd in ('spec','guide'):
            p=subprocess.run([sys.executable,str(ROOT/'evo.py'),cmd],capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr)
            if cmd=='spec':self.assertEqual(json.loads(p.stdout)['version'],'0.24')
            else:self.assertEqual(p.stdout,(ROOT/'AI_QUICK.md').read_text())
    def test_grammar_conformance_examples(self):
        for source in ('fn int f(int x=1)=>x+2','fn f():\n    return 1',
                       'x=(a,b)=>a+b','x=()=>1','x={"a":[1,2,]}',
                       'if true:\n    x=1\nelif false:\n    x=2\nelse:\n    x=3',
                       'try:\n    raise "x"\ncatch e:\n    print e',
                       'xs=[1,2]\nxs[0]++','print [1,2].sum(it if it>1)'):
            with self.subTest(source=source):evo.transpile(source)
        for source in ('fn f(a=1,b)=>a','fn f(a,a)=>a','x=1;print x',
                       'x=1<2<3','test a:\n    assert true\ntest a:\n    assert true',
                       'xs=[1,2]\nxs[0:1]=[]','print [1,2].map(it if it>1)',
                       'try:\n    print 1','if true:\n\tprint 1'):
            with self.subTest(source=source),self.assertRaises(evo.EvoSyntax):evo.transpile(source)
if __name__=="__main__":unittest.main()
