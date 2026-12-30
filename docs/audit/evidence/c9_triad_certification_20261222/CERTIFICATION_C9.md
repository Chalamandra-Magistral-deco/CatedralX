# C9 — CERTIFICACIÓN: CONSUMO DE LA TRÍADA TEMPORAL

**Fecha:** 2026-12-22 <br>
**Commit auditado:** `bb69846cee7fbfc9af506afd381ccaa59b841ba9` <br>
**HEAD de trabajo comparado:** `eeb029ebd4d7cbaf4e6f82b1f65a521e3c65e6b3` <br>
**Estado:** CERTIFICADO <br>
**Veredicto:** CUMPLE_CON_LIMITACIONES

## 1. Objeto de la certificación

Determinar si la tríada temporal calculada por REASON se consume dentro
del ciclo del orquestador y si sus estados tienen autoridad operativa
sobre el flujo.

La comparación entre el commit auditado y el HEAD de trabajo no encontró
cambios semánticos en el nodo inspeccionado.

## 2. Evidencia de llamada y serialización

Archivo: `elite/REASON/orchestrator.py`

- Línea 33: importación de `calcular_triada_temporal` desde
  `.cognitive_state`.
- Línea 284: llamada
  `triada = calcular_triada_temporal(estado_hormonal, error_prediccion=fe)`.
- Línea 513: serialización mediante
  `cognitive["triada_temporal"] = triada`.

La función se ejecuta dentro del ciclo, recibe el estado hormonal local
y el error de predicción, y su resultado se incorpora al objeto cognitivo.
Por tanto, no se trata de una función meramente definida o de código muerto
en la ruta inspeccionada.

## 3. Origen de las señales

El estado hormonal local usado por la tríada incluye:

- Cortisol con valor predeterminado 0.3.
- Ajustes de cortisol asociados a los regímenes Hurst, de +/- 0.1.
- Glutamato con valor predeterminado 0.6.

La llamada utiliza `estado_hormonal` y `fe`. La evidencia inspeccionada
no muestra que se inyecten directamente `entrada.bdnf_plasticidad` ni
`entrada.plasticidad_bloqueada` en esa llamada o en el cálculo del cortisol.

## 4. Dos cadenas diferenciadas

### Cadena A — sensorial

PERCEIVE → TRPV1/BDNF → SensoryInput → orchestrator →
`cognitive.sensores_biologicos` → `percepcion_espacial` →
`authority = diagnostic_evidence_not_gate`.

### Cadena B — tríada hormonal

orchestrator → `estado_hormonal` → `calcular_triada_temporal` →
`pasado_memoria.plasticidad` → `pasado_memoria.estado`
(`BLOQUEADO`/`FIJANDO`) → `cognitive.triada_temporal`.

No se acreditó un puente directo entre el flag BDNF de la cadena A y
el estado `BLOQUEADO` de la cadena B.

## 5. Autoridad operativa de la tríada

La evidencia confirma la escritura de la tríada en
`cognitive["triada_temporal"]`.

No se localizó en el fragmento auditado:

- Una lectura posterior de
  `triada["pasado_memoria"]["estado"] == "BLOQUEADO"` que cambie el flujo.
- Un `growth_allowed=False` derivado directamente de la tríada.
- Una persistencia demostrada de la tríada entre ciclos.

Por tanto, `BLOQUEADO` se clasifica como estado diagnóstico en el alcance
de esta certificación. No debe describirse como veto operativo global.

## 6. Compuerta hormonal separada

Existe una compuerta hormonal distinta de la tríada:

- `orchestrator.py`, línea 425:
  `cortisol_ok = neuro.get("cortisol_ok", True)`.
- `orchestrator.py`, línea 432:
  `size_dsx = 1.0 if cortisol_ok else 0.0`.
- `flujo_neural.py`, líneas 103–104: cálculo de `cortisol_ok` según
  `cortisol_maximo_para_ejecutar` y de `glutamato_ok` según
  `glutamato_minimo_para_ejecutar`.

Esta compuerta afecta `size_dsx`, pero no equivale al estado
`pasado_memoria.estado == "BLOQUEADO"` ni al flag BDNF.

El efecto final de `size_dsx` depende de sus consumidores. Esta
certificación no afirma que equivalga a un bloqueo global de asimilación
o crecimiento.

## 7. Comparación entre revisiones

En la comparación `bb69846` frente a `eeb029e` se mantuvieron en el nodo
inspeccionado:

- La definición, importación y llamada de `calcular_triada_temporal`.
- La serialización de la tríada.
- El transporte y la serialización de señales BDNF/TRPV1.
- La ausencia de consumo operativo acreditado del flag BDNF.

No se identificó diferencia semántica en este nodo.

## 8. Cierre de nodos relacionados

| Nodo | Dictamen |
|---|---|
| C6 — Transducción biológica | CUMPLE |
| C7 — Transporte de sensores | CUMPLE |
| C7.1 — Autoridad diagnóstica | CUMPLE |
| C8 — Cálculo de tríada | CUMPLE |
| C9 — Llamada y serialización de tríada | CUMPLE |

El dictamen general C9 permanece `CUMPLE_CON_LIMITACIONES`.

## 9. Deuda técnica y límites

1. No existe puente demostrado BDNF → cortisol/tríada.
2. No existe evidencia de que `BLOQUEADO` produzca `growth_allowed=False`.
3. No se acreditó persistencia de la tríada entre ciclos en el fragmento
   auditado.
4. No se acreditó causalidad declarada dolor/TRPV1 → bloqueo cognitivo.
5. El docstring biológico debe alinearse con autoridad diagnóstica,
   no con una autoridad de veto que no está demostrada.

## 10. Siguiente nodo de auditoría

Inspeccionar `flujo_neural.py` y `orchestrator.py` en el bloque de la
compuerta DSX; seguir todos los consumidores de `size_dsx` y determinar
si su efecto real es bloqueo de asimilación, bloqueo de crecimiento o
únicamente reducción del tamaño.

No declarar bloqueo global hasta localizar y verificar el consumidor.

## 11. Límite del dictamen

Este certificado documenta el alcance de la inspección indicada y las
evidencias de código señaladas. No acredita por sí solo operación en
producción, causalidad biológica, veto global ni comportamiento runtime
fuera de las rutas inspeccionadas.
