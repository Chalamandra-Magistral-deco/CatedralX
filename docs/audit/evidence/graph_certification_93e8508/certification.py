import hashlib
import json
import platform
import subprocess
import sys
from pathlib import Path
from collections import defaultdict, Counter

import networkx as nx

sys.setrecursionlimit(10000)

HOME = Path.home()
REPO = HOME / "chalamandra/repos/CatedralX"
GRAPH_FILE = HOME / "catedralx_ge_v10_canonical.json"
OUTPUT = HOME / "catedralx_certificacion_integral.json"
SCRIPT = Path(__file__).resolve()

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def git(*args):
    return subprocess.check_output(
        ["git", *args], cwd=REPO, text=True
    ).strip()

# --------------------------------------------------
# A. Identidad y procedencia de los datos
# --------------------------------------------------

raw = GRAPH_FILE.read_bytes()
graph = json.loads(raw)

V = sorted(graph["vertices"])
E = [tuple(e) for e in graph["directed_edges"]]

assert len(V) == len(set(V)), "Vértices duplicados"
assert all(a in V and b in V for a, b in E), "Arista con vértice inexistente"
assert len(E) == len(set(E)), "Aristas dirigidas duplicadas"
assert all(a != b for a, b in E), "Hay bucles propios"

D = nx.DiGraph()
D.add_nodes_from(V)
D.add_edges_from(E)

U = nx.Graph()
U.add_nodes_from(V)
U.add_edges_from((a, b) for a, b in E)

assert D.number_of_nodes() == len(V)
assert D.number_of_edges() == len(E)

# --------------------------------------------------
# B. Tarjan independiente
# --------------------------------------------------

def tarjan_scc(adj):
    index, low = {}, {}
    stack, active, result = [], set(), []
    counter = [0]

    def visit(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        active.add(v)

        for w in adj[v]:
            if w not in index:
                visit(w)
                low[v] = min(low[v], low[w])
            elif w in active:
                low[v] = min(low[v], index[w])

        if low[v] == index[v]:
            component = []
            while True:
                w = stack.pop()
                active.remove(w)
                component.append(w)
                if w == v:
                    break
            result.append(frozenset(component))

    for v in adj:
        if v not in index:
            visit(v)

    return set(result)

# --------------------------------------------------
# C. Kosaraju independiente
# --------------------------------------------------

def kosaraju_scc(adj, reverse):
    visited, order = set(), []

    def first(v):
        visited.add(v)
        for w in adj[v]:
            if w not in visited:
                first(w)
        order.append(v)

    for v in adj:
        if v not in visited:
            first(v)

    assigned, result = set(), set()

    def second(v, component):
        assigned.add(v)
        component.add(v)
        for w in reverse[v]:
            if w not in assigned:
                second(w, component)

    for v in reversed(order):
        if v not in assigned:
            component = set()
            second(v, component)
            result.add(frozenset(component))

    return result

adj = {v: sorted(D.successors(v)) for v in V}
reverse = {v: sorted(D.predecessors(v)) for v in V}

tarjan = tarjan_scc(adj)
kosaraju = kosaraju_scc(adj, reverse)
networkx_scc = {
    frozenset(c) for c in nx.strongly_connected_components(D)
}

# --------------------------------------------------
# D. Puentes y puntos de articulación independientes
# --------------------------------------------------

def bridges_articulations(graph):
    disc, low = {}, {}
    bridges, articulations = set(), set()
    timer = [0]

    def visit(u, parent):
        disc[u] = low[u] = timer[0]
        timer[0] += 1
        children = 0

        for v in graph[u]:
            if v == parent:
                continue

            if v not in disc:
                children += 1
                visit(v, u)
                low[u] = min(low[u], low[v])

                if low[v] > disc[u]:
                    bridges.add(tuple(sorted((u, v))))

                if parent is not None and low[v] >= disc[u]:
                    articulations.add(u)

            else:
                low[u] = min(low[u], disc[v])

        if parent is None and children > 1:
            articulations.add(u)

    for v in graph:
        if v not in disc:
            visit(v, None)

    return bridges, articulations

und = {v: sorted(U.neighbors(v)) for v in V}

custom_bridges, custom_articulations = bridges_articulations(und)

nx_bridges = {
    tuple(sorted(e)) for e in nx.bridges(U)
}
nx_articulations = set(nx.articulation_points(U))

# --------------------------------------------------
# E. Identidad Git y hashes
# --------------------------------------------------

head = git("rev-parse", "HEAD")
tree = git("rev-parse", "HEAD^{tree}")
branch = git("branch", "--show-current")
status = git("status", "--porcelain=v1", "--untracked-files=all")
diff = git("diff", "HEAD", "--binary")

# --------------------------------------------------
# F. Dictamen automático
# --------------------------------------------------

checks = {
    "tarjan_equals_kosaraju":
        tarjan == kosaraju,

    "tarjan_equals_networkx":
        tarjan == networkx_scc,

    "kosaraju_equals_networkx":
        kosaraju == networkx_scc,

    "bridges_equals_networkx":
        custom_bridges == nx_bridges,

    "articulations_equals_networkx":
        custom_articulations == nx_articulations,

    "graph_has_111_nodes":
        len(V) == 111,

    "graph_has_129_directed_edges":
        len(E) == 129,

    "graph_has_128_undirected_edges":
        U.number_of_edges() == 128,

    "git_repository_identified":
        bool(head and tree and branch),

    "script_exists":
        SCRIPT.exists(),
}

result = {
    "checks": checks,
    "all_checks_passed": all(checks.values()),
    "graph": {
        "file": str(GRAPH_FILE),
        "sha256": sha256(raw),
        "nodes": len(V),
        "directed_edges": len(E),
        "undirected_edges": U.number_of_edges(),
    },
    "scc": {
        "tarjan_count": len(tarjan),
        "kosaraju_count": len(kosaraju),
        "networkx_count": len(networkx_scc),
        "nontrivial": [
            sorted(c) for c in sorted(
                tarjan, key=lambda c: (len(c), sorted(c))
            ) if len(c) > 1
        ],
    },
    "undirected_structure": {
        "custom_bridges": len(custom_bridges),
        "networkx_bridges": len(nx_bridges),
        "custom_articulations": len(custom_articulations),
        "networkx_articulations": len(nx_articulations),
        "bridges_equal": custom_bridges == nx_bridges,
        "articulations_equal":
            custom_articulations == nx_articulations,
    },
    "git": {
        "repository": str(REPO),
        "branch": branch,
        "head": head,
        "tree": tree,
        "working_tree_clean": not bool(status),
        "status_porcelain": status,
        "diff_head_sha256": sha256(diff.encode()),
    },
    "execution": {
        "python": platform.python_version(),
        "networkx": nx.__version__,
        "script": str(SCRIPT),
        "script_sha256": sha256(SCRIPT.read_bytes()),
    },
}

canonical = json.dumps(
    result, sort_keys=True, ensure_ascii=False, indent=2
)
OUTPUT.write_text(canonical + "\n", encoding="utf-8")

for name, passed in checks.items():
    print(("PASS" if passed else "FAIL"), name)

print("\nSCC:", len(tarjan), len(kosaraju), len(networkx_scc))
print("PUENTES:", len(custom_bridges), len(nx_bridges))
print("ARTICULACIONES:",
      len(custom_articulations), len(nx_articulations))
print("\nBRANCH:", branch)
print("HEAD:", head)
print("TREE:", tree)
print("WORKING_TREE_CLEAN:", not bool(status))
print("GRAPH_SHA256:", sha256(raw))
print("SCRIPT_SHA256:", sha256(SCRIPT.read_bytes()))
print("ALL_CHECKS_PASSED:", all(checks.values()))
print("MANIFEST:", OUTPUT)
print("MANIFEST_SHA256:", sha256(OUTPUT.read_bytes()))
