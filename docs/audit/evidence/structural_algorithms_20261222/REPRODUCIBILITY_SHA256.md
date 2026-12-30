# Reproducibilidad criptográfica — Algoritmos estructurales

## Identificación

- Proyecto: CatedralX
- Paquete: structural_algorithms_20261222
- Rama de trabajo: audit/graph-certification-evidence-20261222
- Python: 3.14.11

## Entradas verificadas

| Archivo | SHA-256 |
|---|---|
| catedralx_ge_v10_canonical.json | `5761a158450c2885b61fbe63d6ca89d916c5ccf60406c7354e8a2f3107401ac0` |
| catedralx_dag_puentes.json | `29a3470853567d4a6ec99969cf573259861c5b5f7cf1c848eae7707dcdf051f7` |

## Procedimiento

Se ejecutó:

`python3 docs/audit/evidence/structural_algorithms_20261222/reproduce_structural_algorithms.py`

El script verificó primero los hashes de las entradas y reconstruyó el objeto JSON canónico en memoria, utilizando ordenación de claves, UTF-8 y separadores compactos.

## Resultado observado

| Indicador | Resultado |
|---|---:|
| Nodos | 111 |
| Aristas dirigidas | 129 |
| Bytes canónicos | 11,625 |
| SHA-256 esperado | `bb6f469c5ac31836bd633a6c2bfcfc446eca30a20e304dcfb2d3c55e6992b12a` |
| SHA-256 reconstruido | `bb6f469c5ac31836bd633a6c2bfcfc446eca30a20e304dcfb2d3c55e6992b12a` |
| MATCH | `True` |
| Código de salida | `0` |

## Dictamen

**PRUEBA EJECUTADA: APROBADA.**

La reconstrucción produjo exactamente el SHA-256 esperado. Los dos archivos de entrada superaron sus comprobaciones de integridad.

El script informó `OUTPUT_FILE_WRITTEN: NO`: no escribió ni sobrescribió el JSON de referencia.

## Alcance y límites

Esta prueba acredita la reproducibilidad del contenido canónico a partir de las entradas verificadas y del procedimiento ejecutado.

No acredita por sí sola:
- La extracción original completa del grafo desde el código fuente.
- La corrección funcional de todos los algoritmos en cualquier entrada.
- El comportamiento operacional o de seguridad de CatedralX.

## Artefactos

- `reproduce_structural_algorithms.py`: procedimiento ejecutable de reconstrucción y verificación.
- `REPRODUCIBILITY_SHA256.md`: registro de esta ejecución y su dictamen.
