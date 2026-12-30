# Fase 4 — Resiliencia topológica

Estado: evidencia temporal, pendiente de decisión para certificación oficial.

## Identificación
- Repo: CatedralX
- Rama: audit/graph-certification-evidence-20261222
- HEAD: 43b458db596d26f7cbf731574b62640f5465d797
- JSON canónico: ~/catedralx_ge_v10_canonical.json
- SHA256 canónico: 5761a158450c2885b61fbe63d6ca89d916c5ccf60406c7354e8a2f3107401ac0

## Línea base
- Nodos: 111
- Aristas dirigidas: 129
- Aristas no dirigidas: 128
- Componentes débiles: 27
- Componente gigante: 83
- Alcance dirigido: 319
- Nodos aislados: 24
- Lazos dirigidos: 0

## Retirada individual
El nodo más crítico es elite/REASON/orchestrator:
- giant: 83 → 69
- componentes: 27 → 37
- alcance: 319 → 160
- pérdida de alcance: 159

Otros nodos relevantes:
- elite/PERCEIVE/http_transport
- elite/bin/dispatch_agents
- elite/DSX/DEFENSE/guards
- elite/MCX/OPTIMIZE/ganancias
- elite/FEX/GOVERNANCE/economic_cycle
- elite/FEX/FEEDBACK/feedback_loop
- elite/REASON/razon
- elite/REASON/procesador
- elite/PERCEIVE/bunker

## Ataque dirigido
Orden por betweenness basal:
1. elite/REASON/orchestrator
2. elite/PERCEIVE/data_feeder
3. elite/PERCEIVE/http_transport
4. elite/PERCEIVE/stream_altar
5. elite/bin/dispatch_agents
6. elite/FEX/FEEDBACK/feedback_loop
7. elite/REASON/razon
8. elite/DSX/DEFENSE/guards
9. elite/MCX/OPTIMIZE/ganancias
10. elite/FEX/GOVERNANCE/economic_cycle

Resultado tras 10 retiradas:
- nodos restantes: 101
- componentes: 56
- giant: 22
- alcance: 66

## Retirada aleatoria
- Semilla: 20261223
- Trials: 500 por K
- Simulaciones: 5000

K=10:
- Random giant media: 70.33
- Random giant mediana: 72.0
- Random giant rango: 36–79
- Targeted giant: 22
- Random reach media: 247.58
- Targeted reach: 66
- Random componentes media: 28.37
- Targeted componentes: 56

## Dictamen
CatedralX muestra:
- alta tolerancia a fallos aleatorios;
- alta vulnerabilidad a retirada dirigida;
- dependencia fuerte de un núcleo pequeño;
- elite/REASON/orchestrator como punto de articulación principal.

No es un hallazgo de código roto.
Es un hallazgo topológico.

## Integridad
- Los experimentos fueron de solo lectura.
- No modificaron el working tree.
- No modificaron Git.
- Esta persistencia ocurre únicamente en .audit-tmp/fase4_resiliencia.
- La evidencia oficial todavía no se decide.
