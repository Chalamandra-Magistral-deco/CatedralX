#!/usr/bin/env python3
import json
import random
import statistics
import hashlib
from pathlib import Path
from collections import deque

SEED = 20261223
TRIALS = 500
MAX_K = 10

CANON = Path.home() / "catedralx_ge_v10_canonical.json"
EXPECTED_CANON_SHA256 = (
    "5761a158450c2885b61fbe63d6ca89d916c5ccf60406c7354e8a2f3107401ac0"
)

actual_hash = hashlib.sha256(CANON.read_bytes()).hexdigest()
if actual_hash != EXPECTED_CANON_SHA256:
    raise SystemExit("FAIL: hash canónico")

data = json.loads(CANON.read_text(encoding="utf-8"))
V = data["vertices"]
E = data["directed_edges"]
nodes = set(V)

if len(V) != 111 or len(nodes) != 111 or len(E) != 129:
    raise SystemExit("FAIL: estructura canónica")

D = {v: set() for v in V}
U = {v: set() for v in V}

for a, b in E:
    if a not in nodes or b not in nodes:
        raise SystemExit(f"FAIL: arista inválida: {a} -> {b}")
    D[a].add(b)
    U[a].add(b)
    U[b].add(a)


def components(active):
    seen = set()
    sizes = []

    for start in sorted(active):
        if start in seen:
            continue

        stack = [start]
        seen.add(start)
        size = 0

        while stack:
            x = stack.pop()
            size += 1
            for y in U[x]:
                if y in active and y not in seen:
                    seen.add(y)
                    stack.append(y)

        sizes.append(size)

    return sorted(sizes, reverse=True)


def reachability(active):
    total = 0

    for start in active:
        seen = {start}
        q = deque([start])

        while q:
            x = q.popleft()
            for y in D[x]:
                if y in active and y not in seen:
                    seen.add(y)
                    q.append(y)

        total += len(seen) - 1

    return total


def betweenness(active):
    centrality = dict.fromkeys(active, 0.0)

    for source in active:
        stack = []
        predecessors = {v: [] for v in active}
        sigma = dict.fromkeys(active, 0.0)
        distance = dict.fromkeys(active, -1)

        sigma[source] = 1.0
        distance[source] = 0
        q = deque([source])

        while q:
            v = q.popleft()
            stack.append(v)

            for w in U[v]:
                if w not in active:
                    continue

                if distance[w] < 0:
                    distance[w] = distance[v] + 1
                    q.append(w)

                if distance[w] == distance[v] + 1:
                    sigma[w] += sigma[v]
                    predecessors[w].append(v)

        dependency = dict.fromkeys(active, 0.0)

        while stack:
            w = stack.pop()
            for v in predecessors[w]:
                if sigma[w]:
                    dependency[v] += (
                        sigma[v] / sigma[w]
                    ) * (1 + dependency[w])

            if w != source:
                centrality[w] += dependency[w]

    for v in centrality:
        centrality[v] /= 2.0

    return centrality


baseline_sizes = components(nodes)
baseline_giant = baseline_sizes[0]
baseline_components = len(baseline_sizes)
baseline_reach = reachability(nodes)

if (
    baseline_giant != 83
    or baseline_components != 27
    or baseline_reach != 319
):
    raise SystemExit("FAIL: línea base")

ranking = sorted(
    betweenness(nodes).items(),
    key=lambda item: (-item[1], item[0])
)
targeted_order = [v for v, _ in ranking[:MAX_K]]

targeted = {}
active = set(nodes)

for k in range(1, MAX_K + 1):
    active.remove(targeted_order[k - 1])
    sizes = components(active)
    targeted[k] = (
        sizes[0],
        len(sizes),
        reachability(active)
    )

rng = random.Random(SEED)
samples = {
    k: {"giant": [], "components": [], "reach": []}
    for k in range(1, MAX_K + 1)
}

for _ in range(TRIALS):
    permutation = list(V)
    rng.shuffle(permutation)
    removed = set()

    for k in range(1, MAX_K + 1):
        removed.add(permutation[k - 1])
        current = nodes - removed
        sizes = components(current)

        samples[k]["giant"].append(sizes[0])
        samples[k]["components"].append(len(sizes))
        samples[k]["reach"].append(reachability(current))


def describe(values):
    ordered = sorted(values)
    return (
        statistics.mean(values),
        statistics.median(values),
        ordered[0],
        ordered[-1]
    )


print("===== FASE 4 | REPRODUCCION =====")
print("SEMILLA:", SEED)
print("TRIALS POR K:", TRIALS)
print("SIMULACIONES:", TRIALS * MAX_K)
print(
    "BASELINE:",
    baseline_giant,
    baseline_components,
    baseline_reach
)

print("\n===== TARGETED =====")
for k in range(1, MAX_K + 1):
    print(k, targeted_order[k - 1], targeted[k])

print("\n===== RANDOM =====")
for k in range(1, MAX_K + 1):
    g = describe(samples[k]["giant"])
    c = describe(samples[k]["components"])
    r = describe(samples[k]["reach"])
    print(
        k,
        f"giant={g[0]:.2f}/{g[1]:.1f}/{g[2]}/{g[3]}",
        f"components={c[0]:.2f}",
        f"reach={r[0]:.2f}",
        f"target={targeted[k]}"
    )

print("\nRESULTADO: REPRODUCCION COMPLETA")
