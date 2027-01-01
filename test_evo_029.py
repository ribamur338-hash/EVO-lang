"""Graph regression tests: independent small oracles and deep graphs."""
import json
import random
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import evo_runtime as rt
from test_evo_019 import run

class GraphTests(unittest.TestCase):
    def test_orders_and_paths(self):
        g={"s":["a","b","a"],"a":["c"],"b":["c","d"],"c":["s"]}
        old=json.dumps(g)
        self.assertEqual(rt.bfs(g,"s"),["s","a","b","c","d"])
        self.assertEqual(rt.dfs(g,"s"),["s","a","c","b","d"])
        self.assertEqual(rt.hops(g,"s"),{"s":0,"a":1,"b":1,"c":2,"d":2})
        self.assertEqual(rt.shortpath(g,"s","c"),["s","a","c"])
        self.assertIsNone(rt.shortpath(g,"s","x"))
        self.assertEqual(rt.shortpath(g,"x","x"),["x"])
        self.assertEqual(rt.bfs({},"x"),["x"])
        self.assertEqual(rt.dfs(g,"d"),["d"])
        self.assertEqual(json.dumps(g),old)

    def test_random_unweighted(self):
        rng=random.Random(29)
        for _ in range(100):
            n=rng.randrange(1,10);g={i:[j for j in range(n) if rng.random()<.25] for i in range(n)}
            s=rng.randrange(n)
            # Floyd-Warshall oracle, independent of BFS.
            d=[[0 if i==j else 1 if j in g[i] else n+1 for j in range(n)] for i in range(n)]
            for k in range(n):
                for i in range(n):
                    for j in range(n):d[i][j]=min(d[i][j],d[i][k]+d[k][j])
            expected={i:x for i,x in enumerate(d[s]) if x<=n}
            self.assertEqual(rt.hops(g,s),expected)
            self.assertEqual(set(rt.bfs(g,s)),set(expected))
            seen=[]
            def visit(u):
                if u not in seen:
                    seen.append(u)
                    for v in g[u]:visit(v)
            visit(s)
            self.assertEqual(rt.dfs(g,s),seen)
            for t in range(n):
                path=rt.shortpath(g,s,t)
                if t not in expected:self.assertIsNone(path)
                else:
                    self.assertEqual((path[0],path[-1],len(path)-1),(s,t,expected[t]))
                    self.assertTrue(all(v in g[u] for u,v in zip(path,path[1:])))

    def test_weighted(self):
        rng=random.Random(30)
        for _ in range(100):
            n=rng.randrange(1,12)
            g={i:[[j,rng.randrange(15)] for j in range(n) if rng.random()<.3] for i in range(n)}
            s=rng.randrange(n);d={s:0}
            # Bellman-Ford oracle with nonnegative weights.
            for _ in range(n-1):
                for u,edges in g.items():
                    if u in d:
                        for v,w in edges:
                            cost=d[u]+w
                            if v not in d or cost<d[v]:d[v]=cost
            self.assertEqual(rt.dijkstra(g,s),d)
        g={"s":[["a",2**100],[1,2**100],["a",2**101]],"a":[["t",0]],1:[["t",1]]}
        self.assertEqual(rt.dijkstra(g,"s"),{"s":0,"a":2**100,1:2**100,"t":2**100})
        self.assertEqual(rt.dijkstra({},"x"),{"x":0})

    def test_topological(self):
        self.assertEqual(rt.toposort({"a":["c","c"],"b":["c"],"d":[]}),["a","b","d","c"])
        self.assertEqual(rt.toposort({}),[])
        for g in ({"a":["a"]},{"a":["b"],"b":["a"]},{"a":[],"b":["c"],"c":["b"]}):
            with self.assertRaises(rt.EvoError):rt.toposort(g)
        rng=random.Random(31)
        for _ in range(100):
            n=20;g={i:[j for j in range(i+1,n) if rng.random()<.2] for i in range(n)}
            order=rt.toposort(g);pos={v:i for i,v in enumerate(order)}
            self.assertEqual(set(pos),set(g))
            self.assertTrue(all(pos[u]<pos[v] for u,vs in g.items() for v in vs))

    def test_validation_and_deep(self):
        for g in ([],{"a":1},{"a":[True]},{False:[]},{"a":[], "unreachable":[[]]}):
            for fn,args in ((rt.bfs,("a",)),(rt.hops,("a",)),(rt.dfs,("a",)),(rt.shortpath,("a","b")),(rt.toposort,())):
                with self.assertRaises(rt.EvoError):fn(g,*args)
        for w in (-1,True,1.0,float("inf"),"1"):
            with self.assertRaises(rt.EvoError):rt.dijkstra({"unreachable":[["v",w]]},"x")
        with self.assertRaises(rt.EvoError):rt.dijkstra({"a":[["b"]]},"a")
        with self.assertRaises(rt.EvoError):rt.bfs({},True)
        n=6000;g={i:[i+1] for i in range(n-1)}
        self.assertEqual(rt.dfs(g,0),list(range(n)))
        self.assertEqual(rt.shortpath(g,0,n-1),list(range(n)))
        self.assertEqual(rt.toposort(g),list(range(n)))

    def test_profiles_and_standalone(self):
        src='g={"a":["b"],"b":["c"]}\nprint json.stringify([bfs(g,"a"),dfs(g,"a"),hops(g,"a"),shortpath(g,"a","c"),dijkstra({"a":[["b",2]]},"a"),toposort(g)])'
        expected=[["a","b","c"],["a","b","c"],{"a":0,"b":1,"c":2},["a","b","c"],{"a":0,"b":2},["a","b","c"]]
        for profile in (None,"data"):self.assertEqual(json.loads(run(src,profile)),expected)
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"g.evo";out=Path(d)/"g.py";f.write_text(src)
            subprocess.run([sys.executable,"evo.py","compile",str(f),"-o",str(out)],check=True,capture_output=True)
            result=subprocess.run([sys.executable,"-I",str(out)],check=True,capture_output=True,text=True)
            self.assertEqual(json.loads(result.stdout),expected)

    def test_selective_graph(self):
        from evo_bench.selective import select,render
        cards,reason=select("Find a shortest path in a directed graph.","algorithms","function")
        self.assertIsNone(reason)
        self.assertIn("graphs",cards)
        self.assertIn("shortpath(g,s,t)",render("Find a shortest path in a directed graph.","algorithms","function"))
        self.assertNotIn("graphs",select("Compute the sum of a list.","data","function")[0])

if __name__=="__main__":unittest.main()
