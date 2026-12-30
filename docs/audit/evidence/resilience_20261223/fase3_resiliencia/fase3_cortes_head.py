import json, hashlib, subprocess, os
from collections import deque

HEAD = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
TREE = subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], text=True).strip()

# ============================================================
# CARGA: usa tu grafo canónico aquí
# Si ya tienes el JSON generado por la fase topológica,
# pon la ruta en GRAFO_JSON
# ============================================================
GRAFO_JSON = os.environ.get("CATEDRALX_GRAFO", "")

NODOS = []
ARISTAS = []

if GRAFO_JSON and os.path.exists(GRAFO_JSON):
    with open(GRAFO_JSON, encoding="utf-8") as f:
        g = json.load(f)
    NODOS = g.get("nodos", [])
    ARISTAS = [(a["origen"], a["destino"]) for a in g.get("aristas", [])]

# Si está vacío, el script lo marca como PENDIENTE_EXTRACCION
# y NO inventa los 19.
# ============================================================

def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()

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
    # NO ejecuta el sistema.
    # Solo busca en código si hay lógica de degradación / safe / reconcile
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

resultado = {
    "fase": "3",
    "sistema": "CatedralX",
    "head": HEAD,
    "tree": TREE,
    "estado": "INICIALIZADO",
    "grafo_usado": GRAFO_JSON or None
}

if not NODOS or not ARISTAS:
    resultado["estado"] = "PENDIENTE_EXTRACCION_GRAFO"
    resultado["nota"] = "Falta cargar el grafo canonico del HEAD; no se inventan articuladores ni cortes."
else:
    ady_dir, ady_und = construir_ady(NODOS, ARISTAS)
    comps_base = len(componentes_debiles(NODOS, ady_und))
    pares_base = total_pares(NODOS, ady_dir)
    articuladores = tarjan_articuladores(NODOS, ady_und)

    resultado["componentes_base"] = comps_base
    resultado["pares_alcanzables_base"] = pares_base
    resultado["total_articuladores"] = len(articuladores)
    resultado["articuladores"] = articuladores

    cortes = []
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
        cortes.append(corte)

    resultado["cortes"] = cortes
    resultado["estado"] = "TOPOLOGIA_MEDIDA_PENDIENTE_CONTRASTE_SEMANTICO"

out_json = "fase3_cortes_head.json"
with open(out_json, "w", encoding="utf-8") as f:
    json.dump(resultado, f, ensure_ascii=False, indent=2)

print("=== FASE 3 ===")
print("HEAD:", HEAD)
print("TREE:", TREE)
print("Estado:", resultado["estado"])
if "total_articuladores" in resultado:
    print("Articuladores:", resultado["total_articuladores"])
    for a in resultado["articuladores"]:
        print(" -", a)
print("Archivo:", out_json)
print("SHA256:", sha256_file(out_json))
