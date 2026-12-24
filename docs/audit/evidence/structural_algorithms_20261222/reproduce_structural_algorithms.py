#!/usr/bin/env python3
import hashlib
import heapq
import json
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path

sys.setrecursionlimit(10000)
HOME = Path.home()

INPUTS = {
    "catedralx_ge_v10_canonical.json":
        "5761a158450c2885b61fbe63d6ca89d916c5ccf60406c7354e8a2f3107401ac0",
    "catedralx_dag_puentes.json":
        "29a3470853567d4a6ec99969cf573259861c5b5f7cf1c848eae7707dcdf051f7",
}
EXPECTED = "bb6f469c5ac31836bd633a6c2bfcfc446eca30a20e304dcfb2d3c55e6992b12a"

def sha256(data):
    return hashlib.sha256(data).hexdigest()

for filename, expected_hash in INPUTS.items():
    path = HOME / filename
    if not path.is_file():
        raise SystemExit(f"FAIL: falta entrada: {path}")
    actual_hash = sha256(path.read_bytes())
    if actual_hash != expected_hash:
        raise SystemExit(f"FAIL: hash incorrecto: {filename}\n{actual_hash}")

g = json.loads((HOME / "catedralx_ge_v10_canonical.json").read_text())
V = sorted(g["vertices"])
E = sorted(tuple(x) for x in g["directed_edges"])
E_und = sorted({tuple(sorted(e)) for e in E})

adj = defaultdict(set)
radj = defaultdict(set)
und = defaultdict(set)
for a, b in E:
    adj[a].add(b)
    radj[b].add(a)
    und[a].add(b)
    und[b].add(a)

adj = {v: sorted(adj[v]) for v in V}
radj = {v: sorted(radj[v]) for v in V}
und = {v: sorted(und[v]) for v in V}

def bfs(start, graph):
    dist = {start: 0}
    q = deque([start])
    while q:
        x = q.popleft()
        for y in graph[x]:
            if y not in dist:
                dist[y] = dist[x] + 1
                q.append(y)
    return dist

seen = set()
bfs_roots = bfs_tree = bfs_max_level = 0
for v in V:
    if v not in seen:
        d = bfs(v, und)
        seen.update(d)
        bfs_roots += 1
        bfs_tree += len(d) - 1
        bfs_max_level = max(bfs_max_level, max(d.values()))

dir_bfs = {v: bfs(v, adj) for v in V}
reachable = sum(len(d) - 1 for d in dir_bfs.values())

color = {}
dfs_roots = 0
dfs_tree = set()
dfs_back = set()

def dfs_und(u, parent):
    color[u] = 1
    for w in und[u]:
        if w == parent:
            continue
        if w not in color:
            dfs_tree.add(tuple(sorted((u, w))))
            dfs_und(w, u)
        elif color[w] == 1:
            dfs_back.add(tuple(sorted((u, w))))
    color[u] = 2

for v in V:
    if v not in color:
        dfs_roots += 1
        dfs_und(v, None)

index = {}
low = {}
stack = []
on_stack = set()
tarjan = []
counter = [0]

def strongconnect(v):
    index[v] = low[v] = counter[0]
    counter[0] += 1
    stack.append(v)
    on_stack.add(v)
    for w in adj[v]:
        if w not in index:
            strongconnect(w)
            low[v] = min(low[v], low[w])
        elif w in on_stack:
            low[v] = min(low[v], index[w])
    if low[v] == index[v]:
        comp = []
        while True:
            w = stack.pop()
            on_stack.discard(w)
            comp.append(w)
            if w == v:
                break
        tarjan.append(sorted(comp))

for v in V:
    if v not in index:
        strongconnect(v)

visited = set()
finish_order = []

def dfs_order(v):
    visited.add(v)
    for w in adj[v]:
        if w not in visited:
            dfs_order(w)
    finish_order.append(v)

for v in V:
    if v not in visited:
        dfs_order(v)

comp_id = {}
kosaraju = []

def dfs_assign(v, cid, acc):
    comp_id[v] = cid
    acc.append(v)
    for w in radj[v]:
        if w not in comp_id:
            dfs_assign(w, cid, acc)

for v in reversed(finish_order):
    if v not in comp_id:
        acc = []
        dfs_assign(v, len(kosaraju), acc)
        kosaraju.append(sorted(acc))

partition = lambda sccs: sorted(tuple(c) for c in sccs)
sccs = kosaraju
rep = lambda cid: "+".join(sccs[cid])

cedges = sorted({
    (comp_id[a], comp_id[b])
    for a, b in E
    if comp_id[a] != comp_id[b]
})

cadj = defaultdict(set)
indeg = Counter()
for a, b in cedges:
    cadj[a].add(b)
    indeg[b] += 1

remaining = {i: indeg[i] for i in range(len(sccs))}
heap = [(rep(i), i) for i in range(len(sccs)) if remaining[i] == 0]
heapq.heapify(heap)
topo = []

while heap:
    _, x = heapq.heappop(heap)
    topo.append(x)
    for y in sorted(cadj[x], key=rep):
        remaining[y] -= 1
        if remaining[y] == 0:
            heapq.heappush(heap, (rep(y), y))

position = {cid: i for i, cid in enumerate(topo)}
kahn_valid = len(topo) == len(sccs) and all(
    position[a] < position[b] for a, b in cedges
)

def dijkstra(start):
    dist = {start: 0}
    pq = [(0, start)]
    while pq:
        d, x = heapq.heappop(pq)
        if d != dist[x]:
            continue
        for y in adj[x]:
            nd = d + 1
            if y not in dist or nd < dist[y]:
                dist[y] = nd
                heapq.heappush(pq, (nd, y))
    return dist

dijkstra_matches_bfs = all(dijkstra(v) == dir_bfs[v] for v in V)

class UnionFind:
    def __init__(self, items):
        self.parent = {x: x for x in items}
        self.rank = {x: 0 for x in items}

    def find(self, x):
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[x] != root:
            self.parent[x], x = root, self.parent[x]
        return root

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return False
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1
        return True

uf = UnionFind(V)
spanning_forest = []
rejected = []
for a, b in E_und:
    if uf.union(a, b):
        spanning_forest.append([a, b])
    else:
        rejected.append([a, b])

groups = defaultdict(list)
for v in V:
    groups[uf.find(v)].append(v)

component_sizes = sorted((len(c) for c in groups.values()), reverse=True)

dag_file = HOME / "catedralx_dag_puentes.json"
bridges = [
    tuple(e) for e in json.loads(dag_file.read_text())["bridges"]
]
forest_set = {tuple(e) for e in spanning_forest}
bridges_in_forest = all(
    tuple(sorted(e)) in forest_set for e in bridges
)

result = {
    "nodes": len(V),
    "directed_edges": len(E),
    "undirected_edges": len(E_und),
    "bfs_roots": bfs_roots,
    "bfs_tree_edges": bfs_tree,
    "bfs_max_level": bfs_max_level,
    "bfs_directed_reachable_pairs": reachable,
    "dfs_roots": dfs_roots,
    "dfs_tree_edges": len(dfs_tree),
    "dfs_back_edges": len(dfs_back),
    "tarjan_scc": len(tarjan),
    "kosaraju_scc": len(kosaraju),
    "tarjan_equals_kosaraju": partition(tarjan) == partition(kosaraju),
    "scc_nontrivial": [c for c in tarjan if len(c) > 1],
    "kahn_ordered_scc": len(topo),
    "kahn_valid": kahn_valid,
    "condensation_edges": len(cedges),
    "dijkstra_unit_matches_bfs": dijkstra_matches_bfs,
    "union_find_components": len(groups),
    "union_find_component_sizes": component_sizes,
    "union_find_successful_unions": len(spanning_forest),
    "union_find_rejected_cycle_edges": len(rejected),
    "spanning_forest_edges": len(spanning_forest),
    "all_bridges_in_spanning_forest": bridges_in_forest,
    "spanning_forest": spanning_forest,
    "rejected_cycle_edges": rejected,
    "topological_order": [rep(i) for i in topo],
}

canonical = json.dumps(
    result, sort_keys=True, ensure_ascii=False,
    separators=(",", ":")
)
actual = sha256(canonical.encode("utf-8"))
match = actual == EXPECTED

print("PYTHON:", sys.version.split()[0])
print("NODES:", len(V))
print("DIRECTED_EDGES:", len(E))
print("CANONICAL_BYTES:", len(canonical.encode("utf-8")))
print("EXPECTED_SHA256:", EXPECTED)
print("RECONSTRUCTED_SHA256:", actual)
print("MATCH:", match)
print("OUTPUT_FILE_WRITTEN: NO")

sys.exit(0 if match else 1)
