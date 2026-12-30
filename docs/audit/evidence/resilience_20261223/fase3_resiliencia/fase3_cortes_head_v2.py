import json, hashlib, subprocess, os
from collections import deque

HEAD = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
TREE = subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], text=True).strip()
GRAFO_JSON = os.environ.get("CATEDRALX_GRAFO", "")

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()

with open(GRAFO_JSON, encoding="utf-8") as f:
    g = json.load(f)

# ADAPTADOR: nodes / directed_edges
raw_nodes = g.get("nodes", [])
raw_edges = g.get("directed_edges", [])

# Normalizar nodos
NODOS = []
for n in raw_nodes:
    if isinstance(n, str):
        NODOS.append(n)
    elif isinstance(n, dict):
        NODOS.append(n.get("id") or n.get("name") or n.get("path"))
NODOS = [n for n in NODOS if n]

# Normalizar aristas
ARISTAS = []
for e in raw_edges:
    if isinstance(e, list) and len(e) >= 2:
        ARISTAS.append((e[0], e[1]))
    elif isinstance(e, dict):
        u = e.get("origen") or e.get("from") or e.get("source")
        v = e.get("destino") or e.get("to") or e.get("target")
        if u and v:
            ARISTAS.append((u, v))

print(f"Nodos normalizados: {len(NODOS)}")
print(f"Aristas normalizadas: {len(ARISTAS)}")

def construir_ady(nodos, aristas):
    ady_dir = {n: set() for n in nodos}
    ady_und = {n: set() for n in nodos}
    for u, v in aristas:
        if u in ady_dir and v in ady_dir:
            ady_dir[u].add(v)
        if u in ady_und and v in ady_und:
            ady_und[u].add(v)
            ady_und[v].add(u)
    return ady_dir, ady_und

def componentes_debiles(nodos, ady_und):
    visitado = set()
    comps = []
    for n in nodos:
        if n in visitado:
            continue
        q = deque([n])
        visitado.add(n)
        comp = []
        while q:
            u = q.popleft()
            comp.append(u)
            for v in ady_und[u]:
                if v not in visitado:
                    visitado.add(v)
                    q.append(v)
        comps.append(comp)
    return comps

def alcanzables(origen, ady_dir):
    vist = {origen}
    q = deque([origen])
    while q:
        u = q.popleft()
        for v in ady_dir.get(u, set()):
            if v not in vist:
                vist.add(v)
                q.append(v)
    return vist

def total_pares(nodos, ady_dir):
    return sum(len(alcanzables(n, ady_dir)) - 1 for n in nodos)

def tarjan_articuladores(nodos, ady_und):
    visitado = set()
    art = set()
    disc, low, padre = {}, {}, {}
    tiempo = [0]

    def dfs(u):
        visitado.add(u)
        disc[u] = low[u] = tiempo[0]
        tiempo[0] += 1
        hijos = 0
        for v in ady_und[u]:
            if v not in visitado:
                padre[v] = u
                hijos += 1
                dfs(v)
                low[u] = min(low[u], low[v])
                if (padre.get(u) is None and hijos > 1) or \
                   (padre.get(u) is not None and low[v] >= disc[u]):
                    art.add(u)
            elif v != padre.get(u):
                low[u] = min(low[u], disc[v])

    for n in nodos:
        if n not in visitado:
            dfs(n)
    return sorted(art)

def cortar(nodo_corte, nodos, ady_dir, ady_und):
    rest = [n for n in nodos if n != nodo_corte]
    ad = {n: set() for n in rest}
    au = {n: set() for n in rest}
    for u in rest:
        for v in ady_dir[u]:
            if v != nodo_corte:
                ad[u].add(v)
        for v in ady_und[u]:
            if v != nodo_corte:
                au[u].add(v)
    comps = componentes_debiles(rest, au)
    pares = total_pares(rest, ad)
    huerfanos = [n for n in rest if len(alcanzables(n, ad)) <= 1]
    return len(comps), pares, huerfanos

def detectar_safe_reconciliar(nodo):
    patrones = ["SAFE", "safe_mode", "RECONCILIAR", "reconcile", "degrad"]
    hallazgos = []
    try:
        out = subprocess.check_output(
            ["git", "grep", "-n", "-E", "|".join(patrones), "HEAD", "--", "elite"],
            text=True, stderr=subprocess.DEVNULL
        )
        for linea in out.splitlines():
            if nodo.split("/")[-1] in linea or "orchestrator" in linea:
                hallazgos.append(linea)
    except Exception:
        pass
    return {
        "contraste_codigo": hallazgos[:20],
        "estado_operativo": "NO_CONFIRMADO",
        "regla": "Topologia no prueba por si sola que entre a SAFE"
    }

ady_dir, ady_und = construir_ady(NODOS, ARISTAS)
comps_base = len(componentes_debiles(NODOS, ady_und))
pares_base = total_pares(NODOS, ady_dir)
articuladores = tarjan_articuladores(NODOS, ady_und)

resultado = {
    "fase": "3",
    "sistema": "CatedralX",
    "head": HEAD,
    "tree": TREE,
    "grafo_usado": GRAFO_JSON,
    "estado": "TOPOLOGIA_MEDIDA_PENDIENTE_CONTRASTE_SEMANTICO",
    "nodos_count": len(NODOS),
    "aristas_count": len(ARISTAS),
    "componentes_base": comps_base,
    "pares_alcanzables_base": pares_base,
    "total_articuladores": len(articuladores),
    "articuladores": articuladores,
    "cortes": []
}

for i, nodo in enumerate(articuladores, 1):
    c, p, h = cortar(nodo, NODOS, ady_dir, ady_und)
    corte = {
        "cut_id": f"CUT-{i:03d}",
        "nodo": nodo,
        "componentes_despues": c,
        "delta_componentes": c - comps_base,
        "pares_despues": p,
        "pares_perdidos": pares_base - p,
        "huerfanos_count": len(h),
        "huerfanos_muestra": h[:20],
        "severidad_topologica": "CRITICO" if c >= 30 else "ALTO" if c >= 20 else "MEDIO" if c >= 10 else "BAJO",
        "severidad_operativa": "NO_CONFIRMADA",
        "contraste_safe_reconciliar": detectar_safe_reconciliar(nodo)
    }
    resultado["cortes"].append(corte)

out_json = "fase3_cortes_head_v2.json"
with open(out_json, "w", encoding="utf-8") as f:
    json.dump(resultado, f, ensure_ascii=False, indent=2)

print("=== FASE 3 V2 ===")
print("HEAD:", HEAD)
print("TREE:", TREE)
print("Articuladores:", resultado["total_articuladores"])
for a in resultado["articuladores"]:
    print(" -", a)
print("Archivo:", out_json)
print("SHA256:", sha256_file(out_json))
