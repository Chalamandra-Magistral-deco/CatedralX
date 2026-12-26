---
estado: borrador-auditado
alcance: doctrina operativa · diagnóstico de fricción · fail-closed
última_revisión: 2026-12-25
no_certifica: ejecución · permisos reales · cuotas activas
---

# Doctrina — Chalamandra Magistral DecoX

> Este documento describe el terreno ideal. El **Apéndice A** describe el terreno real.

## Apéndice A — Leyes de Fricción

*Contra lo que realmente luchamos cuando todo "parece bien".*

La doctrina describe el terreno ideal. Estas leyes describen el terreno real. Cuando la doctrina falla y no entiendes por qué, aquí empieza la explicación.

### A.1 Las cinco leyes fundamentales

1. **Permisos y facturación son muros invisibles.** Un error ambiguo, sin código claro, no es "algo raro": suele ser un candado que no te avisa que existe. Antes de tocar sintaxis: confirma quién eres, qué puedes hacer y quién paga. Si eso falla, ningún commit lo arregla.
2. **La interfaz gráfica miente sobre el control.** El panel dice "✓ Listo" pero en la terminal falla. La UI es un cliente, no la verdad. La fuente de verdad es siempre: CLI + logs + códigos de salida. Si hay discrepancia, confía en lo que la terminal te dice, no en lo que el panel muestra.
3. **Los scripts son atajos con memoria larga.** Lo que automatizas sin entender no acelera el avance: acelera el desastre. Un script sano nace de un paso manual que ya dominas, es parametrizado, idempotente, sin secretos en texto plano y tiene `--dry-run`. Primero entiéndelo a mano; luego lo conviertes en script.
4. **El "entorno limpio" casi nunca existe.** Parches, variables olvidadas, límites de memoria, conexión inestable: el terreno nunca es prístino. Documenta las irregularidades; no asumas que tu máquina es igual a otra. La pregunta correcta no es "¿qué hice mal?", sino "¿qué condición del entorno no verifiqué?".
5. **Configurar es negociar con el sistema.** Cada línea que pegas abre algo y cierra otra. No copies a ciegas. Versiona tu configuración en Git. Comenta por qué existe cada línea. Cuando algo se rompa, usa `git diff` para ver exactamente qué cambió.

### A.2 Ranking de trabas ocultas — Definición operativa

`Oculto := tiempo hasta detectar + ambigüedad del síntoma + dependencia de otro para arreglar`

| Capa | Detectar | Ambigüedad | Dependencia | Gravedad total |
| :--- | :--- | :--- | :--- | :--- |
| Entrada/Teclado | Baja (caracteres raros) | Baja (lo que ves) | Nula | Baja-media |
| Ejecución | Baja (código de salida, error visible) | Baja | Nula | Baja |
| Configuración | Media (comportamiento incorrecto, sin error) | Baja-media | Nula (`git revert`) | Media |
| Permisos — Identidad | Media-alta (401 genérico) | Media | Nula (solo verificas) | Media-alta |
| Permisos — Autorización | Alta (403 genérico) | Alta | Alta (otro humano decide) | Alta |
| Permisos — Cuota/Billing | Muy alta (se disfraza de lentitud) | Muy alta | Alta (otro humano decide) | Máxima |

Configuración gana en silencio. Permisos gana en lo que importa: horas hasta que alguien con la llave responda. Por eso siempre se revisa primero.

### A.3 Subdivisión de Permisos — diagnóstico en tres pasos

| Sub-capa | Qué verificas | Comando de verificación | ¿Lo resuelves tú? |
| :--- | :--- | :--- | :--- |
| 1a. Identidad | ¿Quién soy realmente? | `gcloud auth list` · `gcloud config get-value account` · `whoami` | Sí (solo tú) |
| 1b. Autorización | ¿Qué me permite hacer este rol? | `gcloud projects get-iam-policy "$PROJ" --filter="bindings.members:$ME"` | Leer · No cambiar |
| 1c. Cuota / Facturación | ¿Hay presupuesto? ¿Se agotó el límite? | `gcloud billing projects describe "$PROJ"` · `gcloud compute project-info describe --format="value(quotas[])"` | Leer · No aumentar |

> **Antes de ejecutar:** `PROJ=<project-id>` y `ME=$(gcloud config get-value account)` deben estar exportados. En Termux/Cloud Shell, si `$ME` queda vacío, `--filter` no matchea y la policy completa se devuelve silenciosamente — falso positivo o falso negativo sin aviso.

> **Regla de oro:** Empieza siempre por identidad. Es la única que puedes descartar sin pedir permiso a nadie. Si identidad está limpia, reduces a la mitad lo que toca buscar.

### A.4 Principio de imitación

Cada capa se disfraza de las capas inferiores a ella, no al revés:

- Token vencido (Identidad) → parece error de red o timeout.
- Cuota agotada (Billing) → parece código lento o problema de performance.
- Permiso faltante (Autorización) → parece "no existe el recurso".
- Variable mal puesta (Config) → parece lógica errónea del programa.

Orden de sospecha canónico:

```text
ENTRADA → IDENTIDAD → AUTORIZACIÓN → CUOTA/BILLING → RED → CONFIGURACIÓN → CÓDIGO
```

### A.5 Condición de aplicabilidad

El ranking es más cierto cuanto menos dueño eres de la plataforma:
- Servidor propio con root: Permisos baja al nivel de Configuración; el orden se aplana.
- Nube / SaaS / plataforma ajena: Permisos sube al primer lugar con diferencia.

Pregunta única antes de diagnosticar: **¿De quién es esta plataforma?**

### A.6 Fórmula ampliada de Control

- Base: `control = quién + dónde + cómo revertir`
- Completa: `control = quién + dónde + cómo revertir + cuándo + cuánto`

### A.7 El sesgo de la mano

La traba más oculta no es una capa: es creer que el problema está donde estás mirando (editor, terminal o consola web) solo porque ahí tienes acción inmediata.

### Bloque rápido de diagnóstico

> **Nota:** Permisos (1a–1c) se evalúa como gate previo en entornos compartidos/GCP. El ranking de gravedad estática es el de A.2; este bloque ordena por sospecha operativa, no por severidad.

```text
CUANDO ALGO FALLA, BUSCA EN ESTE ORDEN:
[ ] 0. ENTRADA          → caracteres raros / pegado incompleto
[ ] 1. PERMISOS
    [ ] 1a. IDENTIDAD   → gcloud auth list / whoami / vigencia de token
    [ ] 1b. AUTORIZACIÓN→ roles efectivos / permiso faltante
    [ ] 1c. CUOTA/BILLING → cuenta activa / límite agotado
[ ] 2. RED              → DNS / puerto / timeout
[ ] 3. CONFIGURACIÓN    → git diff / variables de entorno
[ ] 4. EJECUCIÓN        → exit code / stderr
[ ] 5. CÓDIGO           → último sospechoso
```
