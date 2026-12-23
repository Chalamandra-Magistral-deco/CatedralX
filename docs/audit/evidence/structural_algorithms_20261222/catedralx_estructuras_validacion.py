import hashlib, heapq, json, statistics, sys, time
from collections import defaultdict, deque
from pathlib import Path
import networkx as nx
sys.setrecursionlimit(10000)

home = Path.home()
g = json.loads((home / "catedralx_ge_v10_canonical.json").read_text())
V = sorted(g["vertices"])
E = sorted(tuple(x) for x in g["directed_edges"])
E_und = sorted({tuple(sorted(e)) for e in E})
adj = defaultdict(set); radj = defaultdict(set); und = defaultdict(set)
for a, b in E:
    adj[a].add(b); radj[b].add(a); und[a].add(b); und[b].add(a)
adj = {v: sorted(adj[v]) for v in V}
radj = {v: sorted(radj[v]) for v in V}
und = {v: sorted(und[v]) for v in V}

def bfs(start, graph):
    dist = {start: 0}; q = deque([start])
    while q:
        x = q.popleft()
        for y in graph[x]:
            if y not in dist:
                dist[y] = dist[x] + 1; q.append(y)
    return dist

def dfs_forest(graph):
    seen = set(); order = []
    for start in sorted(graph):
        if start in seen: continue
        stack = [start]
        while stack:
            x = stack.pop()
            if x in seen: continue
            seen.add(x); order.append(x)
            stack.extend(reversed(graph[x]))
    return order

def tarjan(graph):
    index = {}; low = {}; stack = []; on_stack = set()
    result = []; counter = [0]
    def visit(v):
        index[v] = low[v] = counter[0]; counter[0] += 1
        stack.append(v); on_stack.add(v)
        for w in graph[v]:
            if w not in index:
                visit(w); low[v] = min(low[v], low[w])
            elif w in on_stack:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop(); on_stack.discard(w); comp.append(w)
                if w == v: break
            result.append(sorted(comp))
    for v in sorted(graph):
        if v not in index: visit(v)
    return sorted(tuple(c) for c in result)

def kosaraju(graph):
    reverse = {v: [] for v in graph}
    for a, nbrs in graph.items():
        for b in nbrs: reverse[b].append(a)
    visited = set(); order = []
    def visit(v):
        visited.add(v)
        for w in graph[v]:
            if w not in visited: visit(w)
        order.append(v)
    for v in sorted(graph):
        if v not in visited: visit(v)
    assigned = set(); result = []
    def assign(v, acc):
        assigned.add(v); acc.append(v)
        for w in reverse[v]:
            if w not in assigned: assign(w, acc)
    for v in reversed(order):
        if v not in assigned:
            acc = []; assign(v, acc); result.append(sorted(acc))
    return sorted(tuple(c) for c in result)

def dijkstra(start, weighted):
    dist = {start: 0}; pq = [(0, start)]
    while pq:
        d, x = heapq.heappop(pq)
        if d != dist[x]: continue
        for y, w in weighted[x]:
            nd = d + w
            if y not in dist or nd < dist[y]:
                dist[y] = nd; heapq.heappush(pq, (nd, y))
    return dist

def bellman_ford(start, nodes, edges):
    dist = {v: float("inf") for v in nodes}; dist[start] = 0
    for _ in range(len(nodes) - 1):
        changed = False
        for a, b, w in edges:
            if dist[a] + w < dist[b]:
                dist[b] = dist[a] + w; changed = True
        if not changed: break
    negative = any(dist[a] + w < dist[b] for a, b, w in edges)
    return {v: d for v, d in dist.items() if d != float("inf")}, negative

def bipartite(graph):
    color = {}
    for start in sorted(graph):
        if start in color: continue
        color[start] = 0; q = deque([start])
        while q:
            x = q.popleft()
            for y in graph[x]:
                if y not in color:
                    color[y] = 1 - color[x]; q.append(y)
                elif color[y] == color[x]:
                    return False
    return True

def bridges_articulations(graph):
    disc = {}; low = {}; parent = {}; bridges = []; arts = set(); timer = [0]
    def visit(u):
        timer[0] += 1; disc[u] = low[u] = timer[0]; children = 0
        for w in graph[u]:
            if w not in disc:
                parent[w] = u; children += 1; visit(w)
                low[u] = min(low[u], low[w])
                if low[w] > disc[u]: bridges.append(tuple(sorted((u, w))))
                if parent.get(u) is not None and low[w] >= disc[u]: arts.add(u)
            elif w != parent.get(u):
                low[u] = min(low[u], disc[w])
        if parent.get(u) is None and children > 1: arts.add(u)
    for v in sorted(graph):
        if v not in disc:
            parent[v] = None; visit(v)
    return sorted(bridges), sorted(arts)

tests = 0
def check(condition, name):
    global tests
    assert condition, name
    tests += 1
    print("PASS", name)

path = {"a": ["b"], "b": ["a", "c"], "c": ["b"]}
check(bfs("a", path) == {"a": 0, "b": 1, "c": 2}, "bfs_path")
check(sorted(dfs_forest(path)) == ["a", "b", "c"], "dfs_visits_all")
cycle_tail = {"a": ["b"], "b": ["a", "c"], "c": []}
check(tarjan(cycle_tail) == [("a", "b"), ("c",)], "tarjan_cycle_tail")
check(kosaraju(cycle_tail) == tarjan(cycle_tail), "kosaraju_equals_tarjan_synthetic")
weighted = {"a": [("b", 5), ("c", 1)], "b": [], "c": [("b", 1)]}
check(dijkstra("a", weighted)["b"] == 2, "dijkstra_weighted")
dist, neg = bellman_ford("a", ["a", "b", "c"],
                          [("a", "b", 1), ("b", "c", -2), ("a", "c", 4)])
check(dist["c"] == -1 and not neg, "bellman_ford_negative_edge")
_, neg = bellman_ford("a", ["a", "b"], [("a", "b", 1), ("b", "a", -3)])
check(neg, "bellman_ford_negative_cycle")
square = {"a": ["b", "d"], "b": ["a", "c"], "c": ["b", "d"], "d": ["a", "c"]}
triangle = {"a": ["b", "c"], "b": ["a", "c"], "c": ["a", "b"]}
check(bipartite(square) and not bipartite(triangle), "bipartite_square_triangle")
br, ar = bridges_articulations(path)
check(br == [("a", "b"), ("b", "c")] and ar == ["b"], "bridges_articulation_path")

check(len(V) == 111 and len(E) == 129 and len(E_und) == 128, "real_counts")
check(tarjan(adj) == kosaraju(adj), "tarjan_equals_kosaraju_real")
check(len(tarjan(adj)) == 110, "real_scc_110")
reachable = sum(len(bfs(v, adj)) - 1 for v in V)
check(reachable == 319, "real_reachable_319")
br, ar = bridges_articulations(und)
check(len(br) == 39 and len(ar) == 19, "real_bridges_articulations")
check(not bipartite(und), "real_not_bipartite")

expected_hashes = {
    "catedralx_caminos.json":
        "3dffbbdce2ef3d4cdebe1fe2b1ff2e0a0874ef134a994ea90a1575cd966b93ff",
    "catedralx_algoritmos.json":
        "7a0ce6d21e4cf895c097d74d58a5013b8f2eb42c27cd08d56131ffa3482537b4",
    "catedralx_dag_puentes.json":
        "29a3470853567d4a6ec99969cf573259861c5b5f7cf1c848eae7707dcdf051f7",
    "catedralx_clases_grafo.json":
        "f558c629e23480aa9dc8d56a2c3890ced56aef972173ea0fea3dad0060878130",
    "catedralx_metricas.json":
        "e5d6952d9fc41708db1ff492cd73352c20026d222cb8199a602632f4491e74df",
}
for filename, expected in expected_hashes.items():
    data = (home / filename).read_bytes()
    check(hashlib.sha256(data).hexdigest() == expected, f"sha256_{filename}")

weighted_unit = {v: [(w, 1) for w in adj[v]] for v in V}
unit_edges = [(a, b, 1) for a, b in E]
G = nx.Graph(); G.add_nodes_from(V); G.add_edges_from(E_und)
D = nx.DiGraph(); D.add_nodes_from(V); D.add_edges_from(E)

def benchmark(name, fn, repeat):
    times = []
    for _ in range(repeat):
        start = time.perf_counter(); fn()
        times.append((time.perf_counter() - start) * 1000)
    print(f"BENCH {name} median_ms={statistics.median(times):.3f} "
          f"min_ms={min(times):.3f} repeat={repeat}")

benchmark("bfs_all_directed", lambda: [bfs(v, adj) for v in V], 20)
benchmark("dfs_forest_undirected", lambda: dfs_forest(und), 100)
benchmark("tarjan", lambda: tarjan(adj), 100)
benchmark("kosaraju", lambda: kosaraju(adj), 100)
benchmark("bridges_articulations", lambda: bridges_articulations(und), 100)
benchmark("dijkstra_all_unit",
          lambda: [dijkstra(v, weighted_unit) for v in V], 20)
benchmark("bellman_ford_all_unit",
          lambda: [bellman_ford(v, V, unit_edges) for v in V], 5)
benchmark("betweenness_undirected",
          lambda: nx.betweenness_centrality(G), 10)
benchmark("betweenness_directed",
          lambda: nx.betweenness_centrality(D), 10)
print("TESTS_PASSED", tests)
