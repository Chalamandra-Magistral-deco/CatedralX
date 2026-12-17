# CM-AUDIT — Diccionario de métricas

**Estado del documento:** diccionario metodológico inicial; no constituye certificación global.  
**Repositorio:** `Chalamandra-Magistral-deco/CatedralX`  
**Rama de documentación:** `fix/audit-portability-20261214`  
**Regla de publicación:** ninguna métrica se presenta como resultado certificado si no tiene fórmula, numerador, denominador, universo, fuente, snapshot y procedimiento reproducible.

## 1. Convenciones

- **Validado:** definición y cálculo reproducibles para el snapshot indicado.
- **Provisional:** existe evidencia parcial o histórica, pero falta cerrar alcance, fuente o reproducibilidad.
- **Pendiente:** falta una definición operacional, una fuente o un denominador verificable.
- **Separación de planos:** métricas técnicas del repositorio, métricas de contratos, métricas de riesgo y métricas económicas no se agregan entre sí sin un modelo de medición justificado.
- Los porcentajes describen únicamente el universo declarado en cada fila; no deben interpretarse como calidad general del sistema.

## 2. Métricas estructurales y de conformidad

| ID | Indicador | Fórmula | Numerador | Denominador / universo | Unidad | Fuente requerida | Snapshot | Estado |
|---|---|---|---|---|---|---|---|---|
| CM-01 | Integridad del inventario versionado | `N_presentes / N_tracked × 100` | Archivos tracked presentes | Total de archivos tracked del mismo snapshot | % | Inventario físico + Git | Histórico: `596e655` | Validado históricamente: 199/199; no extrapolar a otro commit |
| CM-02 | Resolución de destinos internos | `E_internas_resueltas / E_internas_totales × 100` | Aristas internas cuyo destino se identifica según regla explícita | Total de aristas clasificadas como internas | % | Reporte de grafo + regla de resolución | Fijar SHA del reporte | Pendiente: formalizar criterio |
| CM-03 | Clasificación de dependencias externas | `E_externas_clasificadas / E_externas_identificadas × 100` | Dependencias externas con clasificación asignada | Total de dependencias externas identificadas | % | Reporte de imports + taxonomía externa | Fijar SHA del reporte | Pendiente |
| CM-04 | Declaración de dependencias externas | `E_externas_declaradas / E_externas_identificadas × 100` | Dependencias externas declaradas en el mecanismo acordado | Total de dependencias externas identificadas | % | Grafo de imports + manifiestos/declaraciones | Fijar SHA del reporte | Pendiente; no confundir clasificación con declaración |
| CM-05 | Cobertura de statements | `S_cubiertos / S_medidos × 100` | Statements cubiertos por la ejecución de pruebas | Statements medidos por la misma herramienta y configuración | % | Salida de pytest-cov / coverage | Fijar commit de ejecución | Provisional: 77.05% en una ejecución histórica; no equivale a cobertura funcional, contractual o de requisitos |
| CM-06 | Proporción de propiedades obligatorias | `P_required / P_total × 100` | Propiedades marcadas como requeridas | Propiedades declaradas en los schemas incluidos | % | Tres JSON schemas + extractor reproducible | Fijar SHA de schemas | Validado aritméticamente: 53/60 = 88.33%; no mide conformidad ni validez de datos |
| CM-07 | Cobertura de vectores declarados | `V_verificados / V_declarados × 100` | Vectores verificados con criterio de aceptación | Vectores declarados en el mapa del snapshot | % | `MAPA_SAGRADO.json` + comparador corregido | Fijar SHA del mapa | Provisional: el 9/9 propuesto requiere criterio uniforme y comparador corregido |
| CM-08 | Conformidad de schemas | `Criterios_cumplidos / Criterios_evaluados × 100` | Criterios de schema satisfechos por evidencia | Criterios de conformidad aplicables y evaluados | % | JSON schemas + pruebas de validación | Fijar SHA y suite | Pendiente: definir criterios, ponderación si aplica y datos de prueba |

### 2.1 Desglose obligatorio para relaciones

CM-02, CM-03 y CM-04 son métricas distintas. No deben fusionarse en una sola tasa de “resolución”.

Para el snapshot previamente reportado, el desglose de aristas incluía 50 dependencias **EXTERNO NO_DECLARADO** y 23 **EXTERNO**. Esas categorías deben conservarse visibles hasta definir su tratamiento. No se debe afirmar que las 1,122 aristas están resueltas solo porque todas tengan alguna etiqueta.

## 3. Métricas de trazabilidad y estructura

| ID | Indicador | Fórmula | Numerador | Denominador / universo | Unidad | Fuente requerida | Estado |
|---|---|---|---|---|---|---|---|
| CM-09 | Trazabilidad de elementos | `X_trazables / X_requeridos × 100` | Elementos con vínculo verificable entre origen, implementación y evidencia | Elementos que requieren trazabilidad, según matriz aprobada | % | Matriz de trazabilidad + fuentes enlazadas | Pendiente: definir qué vínculo cuenta como trazable |
| CM-10 | Dependencias documentadas | `D_documentadas / D_identificadas × 100` | Dependencias con documentación localizable y vigente | Dependencias identificadas en el mismo universo | % | Grafo + documentación + manifiestos | Pendiente |
| CM-11 | Completitud de clases | `C_registradas / C_esperadas × 100` | Clases registradas conforme al criterio de inclusión | Clases esperadas en un catálogo y snapshot definidos | % | Inventario AST o catálogo de clases, sin mezclar universos | Pendiente |
| CM-12 | Distribución por familia | `C_familia_activas / C_activas_totales × 100` | Clases activas de la familia | Total de clases activas del mismo universo | % | Inventario reproducible + taxonomía de familias | Pendiente: definir “clase activa” |

**Restricción para CM-11 y CM-12:** los denominadores 24 y 28 mencionados en borradores no se consideran certificados. Antes de usarlos debe definirse “clase activa” mediante reglas reproducibles. No mezclar clases AST, módulos Python, filas AST ni clases candidatas de la ontología empresarial.

## 4. Métricas de riesgo y económicas — plano separado

Estas métricas no forman parte de un índice de conformidad técnica de CatedralX.

| ID | Indicador | Fórmula | Variables necesarias | Unidad | Fuente requerida | Estado |
|---|---|---|---|---|---|---|
| CM-13 | Exposición al riesgo | `R = P × I` | Probabilidad e impacto; escalas, horizonte y método de evaluación definidos | Índice o escala | Registro de riesgos + metodología | Pendiente |
| CM-14 | Margen de contribución | `MC = Ingresos_brutos − Costes_variables` | Ingresos y costes variables del mismo periodo y perímetro | Moneda | Registro contable/financiero | Pendiente |
| CM-15 | Margen de contribución porcentual | `MC / Ingresos_brutos × 100` | Margen de contribución e ingresos brutos; ingresos distintos de cero | % | Registro contable/financiero | Pendiente |
| CM-16 | Conformidad ponderada | `Σ(wᵢ × cᵢ) / Σwᵢ × 100` | Criterios, escalas normalizadas, pesos justificados y evidencia por criterio | % | Matriz de evaluación aprobada | Pendiente: no calcular hasta justificar escalas y pesos |

## 5. Campos obligatorios del registro de cada métrica

| Campo | Contenido requerido |
|---|---|
| ID | Identificador estable (CM-xx) |
| Nombre | Nombre inequívoco del indicador |
| Fórmula | Expresión matemática y reglas de redondeo |
| Numerador | Variable, regla de conteo y universo |
| Denominador | Variable, regla de conteo y universo |
| Unidad | Porcentaje, cantidad, razón, moneda o índice |
| Fuente | Archivo, prueba, comando o reporte exacto |
| Snapshot | SHA completo del commit al que pertenece la evidencia |
| Fecha de ejecución | Fecha y hora de obtención |
| Método | Procedimiento reproducible y configuración |
| Inclusiones / exclusiones | Reglas explícitas del universo |
| Estado | Validado, provisional o pendiente |
| Responsable de validación | Persona que revisó definición y resultado |
| Observaciones | Límites, excepciones y riesgos de interpretación |

## 6. Compuerta de publicación

Una métrica solo puede publicarse como certificada cuando todas estas condiciones sean verdaderas:

`PUBLICABLE = FORMULA ∧ NUMERADOR ∧ DENOMINADOR ∧ UNIVERSO ∧ FUENTE ∧ SNAPSHOT ∧ REPRODUCIBILIDAD`

Si falta una condición, el indicador permanece provisional o pendiente y debe mostrarse como tal. No se calcula un índice global de conformidad hasta que las dimensiones sean comparables y exista una justificación explícita de agregación.

## 7. Exclusiones explícitas

- La cobertura de statements no se denomina “cobertura de evidencia”.
- La proporción de propiedades requeridas no se denomina “conformidad del schema”.
- La clasificación de una dependencia externa no implica que esté declarada.
- La existencia de un vector en el mapa no demuestra por sí sola su conformidad con el código.
- Una media aritmética de porcentajes heterogéneos no constituye automáticamente un índice válido.
- Los resultados históricos no se trasladan a un commit nuevo sin repetir la verificación correspondiente.

## 8. Próximas validaciones metodológicas

1. Formalizar los criterios de CM-02, CM-03 y CM-04 sin reabrir el censo del grafo ya cerrado.
2. Corregir el comparador de vectores antes de certificar CM-07.
3. Identificar el commit exacto y la salida original de la ejecución que produjo CM-05.
4. Asociar CM-06 a los SHA exactos de los tres schemas.
5. Definir “clase activa” antes de calcular CM-11 o CM-12.

**Este documento es el diccionario de métricas. No modifica el código, el mapa ni la visualización HTML.**
