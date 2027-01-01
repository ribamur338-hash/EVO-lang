"""Python counterpart of graphs.evo for the paired example tests."""
from graphlib import TopologicalSorter
from heapq import heappop, heappush

g = {"start": ["a", "b"], "a": ["end"], "b": ["end"]}
paths = {"start": ["start"]}
queue = ["start"]
for node in queue:
    for child in g.get(node, []):
        if child not in paths:
            paths[child] = paths[node] + [child]
            queue.append(child)
print(queue)
print(paths["end"])

order = TopologicalSorter()
for node, children in g.items():
    order.add(node)
    for child in children:
        order.add(child, node)
print(list(order.static_order()))

w = {"start": [("a", 7), ("b", 2)], "b": [("a", 1)], "a": [("end", 3)]}
dist = {"start": 0}
heap = [(0, "start")]
while heap:
    cost, node = heappop(heap)
    if cost != dist[node]:
        continue
    for child, weight in w.get(node, []):
        candidate = cost + weight
        if child not in dist or candidate < dist[child]:
            dist[child] = candidate
            heappush(heap, (candidate, child))
print(dist)
