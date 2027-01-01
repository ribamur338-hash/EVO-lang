# EVO 0.29: graph algorithms

Graph operations are six standard-library utilities; no grammar change and no
external runtime dependency. They work in the data profile and standalone
compiler. Only trusted programs; the runtime is not a security sandbox.

## Semantics

Directed adjacency maps hold integer or string vertex IDs and lists of
neighbors. Missing keys are sinks (including an absent start); reverse edges
must be explicit. Validate all edges, even unreachable ones. Reject bool,
invalid graph/adjacency/edge types, and invalid weights. Do not mutate inputs.
Duplicate edges and self-loops are allowed, except directed cycles prevent
topological ordering. Use string IDs for JSON round trips.

- bfs(g,s): breadth-first list, discovering each vertex once in adjacency order.
  The output list is the work queue, avoiding O(n) front removal.
- dfs(g,s): depth-first preorder following adjacency lists; uses an explicit
  iterator stack, so long chains do not consume Python recursion depth.
- hops(g,s): map of reachable vertices to minimum edge count (start 0).
- shortpath(g,s,t): first discovered minimum-hop path including endpoints, or
  null when unreachable. BFS predecessor table, reconstruct once; s=t gives [s].
- dijkstra(g,s): reachable minimum total weight map. Graph edges now have form
  [neighbor,weight]. Nonnegative exact integers only, including zero; disallow
  floats, bool and negative weights. Arbitrary-precision integer sums. Heap
  uses serial tie breaker, not vertex comparisons; stale entries skipped.
- toposort(g): Kahn indegree algorithm; include declared keys and implicit
  sinks; FIFO ties use given key/adjacency order. Cycle raises EvoError.

Full validation is O(V+E); BFS/DFS/hops/shortpath/toposort run O(V+E) graph
operations. Dijkstra uses a binary heap with stale entries, up to O(E) heap
entries and O((V+E) log(1+E)) graph operations in the worst case, excluding
large-integer arithmetic and hashing costs. Reachability traversals only
store reachable state after validation. Resource exhaustion is possible.

## Source and correctness comparison

Run:
    python benchmark_graphs.py --tokens --out evo_graph_results.json

Six separately authored graph tasks, five explicit expected results each,
verified with EVO, Python and JavaScript (Node). Full solve(x) source,
including imports where needed; calling runtime/library code is not counted
as source in any language. Python and JavaScript references are straightforward
standard-library/built-in implementations, not external graph libraries;
they assume valid shared-domain inputs. JS fixtures use ordinary string labels
(non-integer-like, no prototype collision), safe integer weights/costs.
Python/JS DFS reference recursion and JS dense Dijkstra are not intended
to handle all EVO domains. Counted source is not an end-to-end usage metric.

| Tokenizer | EVO | Python | JavaScript |
|---|---:|---:|---:|
| o200k_base | 48 | 422 | 440 |
| cl100k_base | 48 | 419 | 440 |

30/30 fixture results for each language. Random small graphs compare
unweighted distances with Floyd-Warshall, traversals with recursive reference,
weighted distances with Bellman-Ford; test topological properties, duplicate
edges, cycles including disconnected cycles, zero weights, mixed vertex
types, large exact weights and deep 6000-vertex chains. The existing public
100-task/300-case reference corpus is unchanged, and 300/300 pass per language.
216 unit tests, 11 native tests, 20/20 known-broken starters detected.

## Local runtime measurements

Fixed inputs, Python 3.12.16 x86_64, five repetitions median, independent
tracemalloc peak, same outputs checked before timing. EVO validates every
edge; Python baselines assume valid graph. No blanket performance claim.

| Input / baseline | Python ms | EVO ms | Peak traced bytes Python / EVO |
|---|---:|---:|---:|
| 40k star BFS, list pop(0) | 143.615 | 5.449 | 2794808 / 2794936 |
| 40k star BFS, indexed list | 4.592 | 5.358 | 2794768 / 2794936 |
| 1600 sparse weighted graph, dense scan | 113.607 | 3.383 | 238184 / 222484 |

EVO beats naive list-front removal and dense scan baselines, not the
optimized indexed-list BFS (validation overhead). Not a comparison against
an optimized equivalent Python heap or third-party graph library.

## Context and limitations

A dedicated selective graph card triggers on public graph words, avoiding
broadcast of graph guidance to ordinary collections. Compact fallback also
adds graph documentation. Across original 100 prompts selective totals
63024/62720 vs 62027/61701 in 0.28; Python without guide remains 7252/7250.
Fixed-corpus source totals 1317/1311 vs Python 2071/2068, unchanged since 0.28.
Graph extension counts are separate; do not merge frozen-corpus history.
Neither runtime nor context measurements prove real model token savings or
independent model proficiency.
