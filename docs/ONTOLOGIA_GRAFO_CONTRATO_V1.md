# Contrato ontológico para cartografía verificable — v1

**Estado:** propuesta normativa para revisión; no certifica por sí sola ningún grafo.  
**Ámbito:** cartografía estática y de fronteras de CatedralX y Agents.  
**Principio rector:** ninguna relación se acepta por su representación visual; requiere identidad, tipificación, dominio, rango y evidencia trazable.

## 1. Universo ontológico

El universo mínimo se define como:

\[
\mathcal O=(C,P,E,R)
\]

- **C — Clases:** tipos de componentes del dominio.
- **P — Propiedades:** predicados tipados que describen conexiones posibles.
- **E — Entidades:** instancias identificables observadas en un repositorio o entorno.
- **R — Relaciones:** instancias concretas de propiedades entre entidades.

Una propiedad no es una relación. Una clase no es una entidad. Dominio y rango se expresan sobre clases; las relaciones conectan entidades.

### 1.1 Tipificación

Para permitir que una entidad tenga más de un tipo compatible, la asignación general es:

\[
\tau:E\rightarrow\mathcal P(C)
\]

Cuando el dominio garantice una sola clase por entidad, puede usarse la forma restringida \(\tau:E\rightarrow C\).

Cada entidad debe tener un identificador estable dentro de su universo. La identidad no se deduce solo del nombre visible: debe derivarse de una ruta, símbolo, recurso o identificador verificable.

### 1.2 Firma de propiedades

Cada propiedad \(p\in P\) declara:

\[
\operatorname{Dom}(p)\subseteq C,\qquad
\operatorname{Ran}(p)\subseteq C
\]

Una relación candidata \(r=(s,p,o)\) solo puede aceptarse si:

\[
s,o\in E\land p\in P
\]

\[
\tau(s)\cap\operatorname{Dom}(p)\ne\varnothing
\]

\[
\tau(o)\cap\operatorname{Ran}(p)\ne\varnothing
\]

Si la tipificación, el dominio o el rango no pueden probarse, la relación no se eleva a confirmada.

## 2. Entidades y clases canónicas para la cartografía

| Clase | Definición | Identidad mínima |
|---|---|---|
| `Repository` | Repositorio Git | owner/name + commit |
| `Module` | Módulo o unidad importable | repository + ruta normalizada |
| `Symbol` | Función, clase, método o símbolo | módulo + nombre cualificado + tipo de símbolo |
| `Process` | Proceso, worker, daemon o entrypoint ejecutable | módulo/símbolo + modo de arranque |
| `Endpoint` | Ruta o interfaz HTTP/IPC expuesta o consumida | protocolo + dirección + ruta/identificador |
| `Resource` | Archivo, ledger, store, socket u otro recurso | tipo + ruta/identificador canónico |
| `EnvironmentVariable` | Variable de entorno referenciada | nombre exacto + ámbito |
| `ExternalPackage` | Dependencia externa declarada o importada | nombre normalizado + versión si está disponible |
| `ArchitecturalLayer` | Capa o dominio arquitectónico documentado | identificador de capa |

Una entidad solo se incorpora como **observada** cuando existe evidencia en el commit examinado. Una mención documental puede crear una entidad documental o una observación, pero no prueba que exista un componente ejecutable.

## 3. Catálogo de propiedades y firmas

| Grupo | Propiedad | Dominio | Rango | Evidencia mínima |
|---|---|---|---|---|
| G1 Imports | `imports` | Module | Module o ExternalPackage | AST/import statement y resolución del destino |
| G2 Calls | `calls` | Symbol | Symbol | nodo de llamada y resolución estática demostrable |
| G3 Fronteras | `starts_process` | Symbol | Process | entrypoint/registro de proceso identificable |
| G3 Fronteras | `exposes_endpoint` | Process o Symbol | Endpoint | registro de ruta/handler |
| G3 Fronteras | `calls_endpoint` | Symbol o Process | Endpoint | cliente/solicitud y destino identificable |
| G3 Fronteras | `reads_resource` | Symbol o Process | Resource | operación de lectura identificable |
| G3 Fronteras | `writes_resource` | Symbol o Process | Resource | operación de escritura identificable |
| G3 Fronteras | `reads_environment` | Symbol o Process | EnvironmentVariable | acceso al nombre exacto |
| G3 Fronteras | `writes_environment` | Symbol o Process | EnvironmentVariable | mutación explícita del entorno |
| G4 Arquitectura | `belongs_to_layer` | Module, Symbol o Process | ArchitecturalLayer | regla de clasificación explícita y versionada |

El catálogo es extensible, pero ninguna propiedad nueva se utiliza hasta declarar su dominio, rango, semántica, evidencia mínima y reglas de resolución.

## 4. Separación obligatoria de universos G1–G4

Los grupos son capas de evidencia independientes. No se infieren unas de otras.

- **G1 — Imports:** dependencias estáticas entre módulos. Un import no prueba ejecución.
- **G2 — Calls:** llamadas detectadas. El destino solo se registra como relación `calls` si se resuelve; llamadas dinámicas o ambiguas permanecen como observaciones no resueltas.
- **G3 — Fronteras:** procesos, HTTP, sockets, endpoints, variables de entorno y recursos. La existencia de una URL o cadena no demuestra que un servicio remoto esté activo.
- **G4 — Arquitectura:** clasificación de módulos, símbolos y procesos en capas. La clasificación debe tener regla y procedencia; no debe inventarse a partir del nombre del directorio.

Una misma entidad puede participar en más de una capa, pero las aristas conservan su propiedad y evidencia originales. No se fusionan imports, calls, fronteras y pertenencia arquitectónica en una arista genérica.

## 5. Evidencia y estado de las afirmaciones

Cada relación aceptada debe apuntar a uno o más registros de evidencia con, como mínimo:

- repositorio y commit exactos;
- ruta del archivo;
- rango de líneas o localizador AST/símbolo;
- extractor y versión;
- hash del contenido o del artefacto de evidencia;
- tipo de observación: estática, prueba automatizada o runtime;
- resultado de resolución y validación.

La evidencia documental, estática, de pruebas y runtime no es intercambiable. En particular, un test con mocks no demuestra conectividad con un servicio real.

### 5.1 Estados

| Estado | Significado |
|---|---|
| `ACCEPTED` | Relación tipada, dentro de dominio/rango y respaldada por evidencia suficiente para el nivel declarado |
| `UNCERTAIN` | Hay indicios, pero la resolución o semántica no es concluyente |
| `REJECTED` | La afirmación contradice evidencia o una restricción formal |
| `BLOCKED_MISSING_INPUT` | Falta un insumo obligatorio para resolver o validar |
| `UNKNOWN` | No existe evidencia suficiente para afirmar o negar |

Los estados no se convierten automáticamente entre sí. Una relación `UNCERTAIN`, `UNKNOWN` o `BLOCKED_MISSING_INPUT` no se dibuja como conexión confirmada.

### 5.2 Referencias no resueltas

Las referencias sin destino demostrable se conservan como **observaciones de referencia** con texto original, ubicación, capa, causa de no resolución y estado. No se crean entidades destino ficticias ni aristas aceptadas para hacer que el grafo cierre.

Ejemplos: import no resuelto, llamada dinámica, endpoint construido en runtime, recurso derivado de configuración ausente.

## 6. Contrato de registro

Forma conceptual de una entidad:

```json
{
  "entity_id": "repo:owner/name@commit:module:path/to/module.py",
  "class": "Module",
  "repository": "owner/name",
  "commit": "<full-commit-sha>",
  "locator": {"path": "path/to/module.py"},
  "evidence_ids": ["ev:<stable-id>"]
}
```

Forma conceptual de una relación:

```json
{
  "relation_id": "rel:<stable-id>",
  "subject": "entity:<source-id>",
  "property": "imports",
  "object": "entity:<target-id>",
  "status": "ACCEPTED",
  "layer": "G1",
  "evidence_ids": ["ev:<stable-id>"],
  "validation": {
    "typing": "PASS",
    "domain": "PASS",
    "range": "PASS",
    "existence": "PASS"
  }
}
```

Forma conceptual de una referencia no resuelta:

```json
{
  "observation_id": "obs:<stable-id>",
  "layer": "G1",
  "kind": "unresolved_import",
  "source_entity": "entity:<source-id>",
  "raw_reference": "package.module",
  "status": "UNKNOWN",
  "reason": "target_not_resolved",
  "evidence_ids": ["ev:<stable-id>"]
}
```

Los ejemplos son plantillas, no datos observados. Los identificadores entre signos angulares deben reemplazarse por valores derivados de evidencia.

## 7. Invariantes de aceptación

Una relación solo obtiene `ACCEPTED` cuando todas las condiciones aplicables pasan:

1. El sujeto, la propiedad y el objeto existen en sus catálogos.
2. Las entidades tienen clases declaradas y verificables.
3. La propiedad declara dominio y rango.
4. Los tipos del sujeto y objeto satisfacen dominio y rango.
5. La relación tiene evidencia localizable en el commit declarado.
6. El extractor no confundió una referencia textual con una conexión efectiva.
7. La capa G1, G2, G3 o G4 está correctamente asignada.
8. No existe contradicción conocida ni una resolución posterior que invalide el destino.

Si una condición falla, el resultado se rechaza o permanece no resuelto según la causa; nunca se corrige silenciosamente.

## 8. Niveles de verificación

| Nivel | Qué demuestra | Qué no demuestra |
|---|---|---|
| V1 — Existencia | Entidad o referencia presente en el commit | Ejecución |
| V2 — Tipificación | Clase, propiedad, dominio y rango coherentes | Comportamiento runtime |
| V3 — Validación estática | Relación derivada reproduciblemente del código | Actividad en producción |
| V4 — Prueba | Comportamiento cubierto por una prueba identificada | Servicio remoto real si se usan mocks |
| V5 — Runtime | Actividad observada en entorno, proceso y ventana identificados | Validez universal fuera de esa observación |

El nivel se asigna por relación y evidencia, no por repositorio completo. Un grafo puede contener relaciones con distintos niveles.

## 9. Validaciones automatizables

El validador común deberá comprobar:

- unicidad de `entity_id`, `relation_id`, `observation_id` y `evidence_id`;
- existencia de referencias a entidades, propiedades y evidencias;
- pertenencia de tipos al dominio/rango;
- correspondencia entre capa y propiedad;
- rechazo de relaciones aceptadas sin evidencia;
- conservación de observaciones no resueltas;
- ausencia de conversión automática de observaciones a relaciones;
- reproducibilidad por commit, extractor y hash;
- separación de grafos G1, G2, G3 y G4.

Las pruebas basadas en propiedades pueden explorar invariantes y casos límite, pero no constituyen una demostración matemática universal ni sustituyen la evidencia de origen.

## 10. Regla de fuente única

Este documento es la especificación canónica del contrato ontológico. Agents debe consumir su versión identificada y no mantener una segunda especificación divergente. Los fixtures locales pueden probar compatibilidad, pero no redefinir clases, propiedades, firmas ni estados.

**Criterio de cierre:** la cartografía solo se considera verificable cuando cada arista aceptada puede reconstruirse desde su evidencia y cada referencia no resuelta permanece visible sin transformarse artificialmente en una dependencia confirmada.
