# Especificación de referencia — Organismo biomimético de CatedralX

- **Identificador:** CX-BIO-ORG-001
- **Versión:** 1.0.0-draft
- **Estado:** especificación objetivo en contraste con código; no certifica operación física ni integración completa.
- **Repositorio:** `Chalamandra-Magistral-deco/CatedralX`
- **Rama de trabajo:** `spec/organismo-biomimetico-v1`
- **Base inspeccionada:** `main`
- **Regla de cambio:** ninguna magnitud, conexión o capacidad pasa a IMPLEMENTADA, VALIDADA u OPERATIVA sin evidencia identificable.

## 0. Propósito y principio rector

Esta especificación define el organismo biomimético como un **sistema de regulación distribuida**. La VRFB es el núcleo energético electroquímico de referencia; no es el organismo completo. El corazón es el subsistema hidráulico que hace circular los electrolitos; la homeostasis es la función coordinadora de regulación y estabilidad; los seis moduladores ajustan el comportamiento computacional mediante señales y políticas.

La analogía biológica organiza responsabilidades. No convierte nombres biológicos en mecanismos físicos, ni una simulación en un dispositivo electroquímico.

**Separación obligatoria de dominios:**

1. **Dominio electroquímico:** especies de vanadio, concentraciones, volúmenes, estado de carga, potencial, corriente, potencia, caudal, temperatura, membrana y pérdidas.
2. **Dominio hidráulico:** bombas, tuberías, depósitos, caudales, presión, resistencia hidráulica y circulación de cada electrolito.
3. **Dominio de control/homeostasis:** estados estimados, consignas, límites, alarmas, modos y decisiones de control.
4. **Dominio computacional:** variables endocrinas modeladas, presupuesto de cómputo, créditos virtuales, colas, CPU/RAM y gobernanza de ejecución.

No se permite sumar, sustituir ni convertir magnitudes entre dominios sin una función de transformación explícita, dimensionalmente válida y probada.

## 1. Clasificación de evidencia

Cada afirmación y cada panel debe usar uno de estos estados:

- **V — Verificado en código:** ruta, símbolo y comportamiento inspeccionados en un SHA concreto.
- **T — Verificado por prueba:** test identificado y resultado de ejecución asociado al SHA.
- **R — Verificado en runtime:** telemetría o traza del entorno, instancia y periodo indicados.
- **D — Derivado:** consecuencia aritmética o lógica reproducible de datos V/T/R.
- **C — Candidato:** diseño propuesto o hipótesis pendiente de implementación/validación.
- **ND — No determinado:** dato no disponible; no equivale a cero.
- **B — Bloqueado:** falta una precondición, integridad, autorización o evidencia necesaria.

V no implica T; T no implica R. La existencia de un archivo no demuestra conexión, integración, despliegue ni actividad.

## 2. Arquitectura maestra de nueve paneles

Los nueve paneles son una vista de responsabilidades y no nueve procesos necesariamente independientes. La ubicación en el panel no determina por sí sola la secuencia de ejecución.

| Panel | Subsistema | Función objetivo | Dominio primario | Estado inicial de evidencia |
|---|---|---|---|---|
| 1 | Sensorial | Percibir, validar y contextualizar observaciones | Computacional | V: existe PERCEIVE; rutas concretas dependen del entrypoint |
| 2 | Dopaminérgico | Modular motivación, prioridad y selección de objetivos | Computacional | V: `dopamina_D` existe en ProcesadorEndocrino; no es dopamina química |
| 3 | Corazón biomimético | Circular por separado anolito y catolito | Hidráulico | C: no se ha acreditado circuito de bombas VRFB en el código inspeccionado |
| 4 | Serotoninérgico | Modular estabilidad, persistencia y sensibilidad | Computacional | V: `serotonina_S` existe en ProcesadorEndocrino |
| 5 | VRFB | Almacenar energía electroquímica y convertirla en energía eléctrica | Electroquímico | C: `BateriaVanadioReal` no acredita una VRFB física completa |
| 6 | Acetilcolinérgico | Modular atención, selección y ganancia de señales | Computacional | C: interfaz/subsistema independiente por acreditar |
| 7 | Glutamatérgico | Modular excitación, actualización y aprendizaje | Computacional | C: interfaz/subsistema independiente por acreditar |
| 8 | Gabérgico | Modular inhibición, supresión y límites de activación | Computacional | C: interfaz/subsistema independiente por acreditar |
| 9 | Noradrenalinérgico | Modular alerta, vigilancia y respuesta a eventos | Computacional | C: no se ha acreditado variable noradrenérgica independiente |

### 2.1 Seis moduladores

Los seis moduladores son controladores computacionales inspirados en funciones neurobiológicas. Cada uno debe especificar:

- señal de entrada, fuente, unidad, timestamp y frescura;
- estado interno y rango válido;
- función de transformación y parámetros;
- salida, consumidores y efecto permitido;
- límites, saturación y modo degradado;
- persistencia, si existe;
- pruebas unitarias, de contrato, interacción y fallo.

Ningún modulador puede modificar directamente concentraciones químicas, caudales, voltajes o carga física. Solo puede proponer consignas o modificar prioridades dentro de un contrato de control autorizado.

**Corrección terminológica:** el código inspeccionado contiene `adrenalina_A`, no una variable `noradrenalina`. Adrenalina y noradrenalina no son intercambiables. BDNF es un factor neurotrófico, no un neurotransmisor. AMPA y NMDA son receptores de glutamato. GABA es un neurotransmisor inhibidor; no debe declararse implementado por una etiqueta visual. El locus coeruleus se asocia principalmente con señalización noradrenérgica.

## 3. Núcleo electroquímico VRFB

### 3.1 Química de referencia

La VRFB convencional usa dos electrolitos acuosos basados en vanadio, separados por una membrana de intercambio iónico:

- **Anolito / lado negativo:** pareja `V²⁺ / V³⁺`.
- **Catolito / lado positivo:** pareja `VO²⁺ / VO₂⁺` (vanadio IV/V, según la notación química usada en la documentación del proyecto).
- **Stack/celda:** electrodos negativo y positivo, canales de flujo y membrana.
- **Depósitos:** reserva independiente de cada electrolito.
- **Bombas y circuito hidráulico:** circulación independiente de ambos electrolitos.
- **Circuito eléctrico externo:** transferencia de corriente hacia/desde la carga o fuente.

La membrana permite el transporte iónico necesario para mantener electroneutralidad y cerrar el circuito iónico, limitando la mezcla directa de los electrolitos. No se modelará como una barrera perfectamente impermeable ni como un conductor electrónico.

### 3.2 Reacciones

Durante **descarga**:

Electrodo negativo (oxidación):
`V^{2+} -> V^{3+} + e^-`

Electrodo positivo (reducción):
`VO_2^+ + 2H^+ + e^- -> VO^{2+} + H_2O`

Reacción global de descarga:
`V^{2+} + VO_2^+ + 2H^+ -> V^{3+} + VO^{2+} + H_2O`

Durante **carga**, las reacciones ocurren en sentido inverso. La polaridad de operación y los signos de corriente deben declararse en una única convención del modelo y comprobarse con pruebas.

### 3.3 Estados operativos no intercambiables

- **CHARGE:** entrada de energía eléctrica y regeneración de estados redox.
- **DISCHARGE:** conversión de energía química en energía eléctrica entregada al circuito.
- **REST / OPEN_CIRCUIT:** corriente externa nula o despreciable; puede haber relajación y procesos parásitos. No equivale a carga ni descarga.
- **FAULT / ISOLATED:** estado de protección ante condición fuera de límites.

La recuperación del estado de carga se produce por carga, no por reposo. La circulación de electrolitos puede tener condiciones específicas según el diseño, pero no cambia la definición electroquímica de esos estados.

### 3.4 Ecuaciones físicas que debe contener el modelo

El modelo se implementará por capas, de menor a mayor fidelidad:

1. **Balance de especies:** para cada especie (i), volumen y depósito:
   `dn_i/dt = entradas_i - salidas_i + generación_i - consumo_i`.
2. **Balance de carga:** relación entre corriente, electrones transferidos y cambio de moles redox mediante la ley de Faraday.
3. **Potencial de equilibrio:** ecuación de Nernst por semirreacción, con concentraciones/actividades químicas correctas, temperatura absoluta, número de electrones y potencial estándar documentado.
4. **Voltaje terminal:** potencial de equilibrio menos/ más términos de pérdidas óhmicas, activación y transporte, con convención de signos explícita.
5. **Potencia:** `P = V_terminal * I`, con signo y modo de operación declarados.
6. **Energía:** integral temporal de potencia; unidad SI joule, y conversión explícita a Wh/kWh cuando proceda.
7. **Estado de carga:** estimación basada en inventario de especies redox y capacidad definida; no inferida de una hormona ni de un score.
8. **Pérdidas:** autodescarga, crossover, reacciones parásitas y eficiencia coulómbica/energética solo si hay parámetros y datos que las sustenten.

No se fijarán coeficientes, capacidades, voltajes nominales ni eficiencias por intuición. Cada parámetro tendrá símbolo, unidad, fuente, incertidumbre, rango y método de calibración.

### 3.5 Restricciones científicas

- No usar dopamina, cortisol o serotonina como concentraciones de especies electroactivas.
- No llamar potencial físico a un score, beta o variable adimensional.
- No atribuir ORR, enzimas redox o emulsiones a una VRFB convencional sin un diseño experimental específico y evidencia.
- No aplicar Nernst con cocientes de variables computacionales.
- No asignar voltaje, corriente, potencia o capacidad nominal hasta contar con diseño, datos o fuente verificable.

## 4. Corazón biomimético: subsistema circulatorio

El corazón es el subsistema de transporte hidráulico, distinto de la batería y de la homeostasis.

### 4.1 Elementos objetivo

- bomba del circuito de anolito;
- bomba del circuito de catolito;
- depósitos separados;
- tuberías, válvulas, sensores de caudal y presión;
- canales de flujo del stack;
- control de bomba y condiciones de aislamiento.

La independencia hidráulica de los dos circuitos debe conservarse. No se asumirá que existe una bomba física en CatedralX porque exista un proceso denominado heartbeat.

### 4.2 Modelo mínimo

Para cada circuito (k in {anolyte, catholyte}):

- caudal volumétrico (Q_k) [m³/s];
- presión diferencial (Delta p_k) [Pa];
- velocidad de bomba (N_k) [unidad definida por el actuador];
- volumen de depósito (V_k) [m³];
- temperatura (T_k) [K];
- potencia hidráulica ideal (P_{hyd,k} = Delta p_k Q_k) [W].

La potencia eléctrica de bomba requiere eficiencia y curva de bomba verificadas. Las relaciones presión-caudal-resistencia solo se usarán bajo los supuestos físicos adecuados al régimen y geometría; no se trasladará automáticamente Poiseuille al software.

### 4.3 Evidencia actual

La búsqueda de código encontró `heartbeat()` en `elite/PERCEIVE/bunker.py`, descrito como heartbeat de RSX. No acredita una bomba ni circulación de electrolitos. En las rutas inspeccionadas no se localizó una implementación demostrada de bombas, tuberías, caudal o presión VRFB.

Por tanto, **corazón circulatorio físico: C / no acreditado**.

## 5. Homeostasis distribuida

La homeostasis es una función de coordinación transversal. No es sinónimo de `homeostasis.py`, ni debe centralizar todas las responsabilidades en un solo módulo.

Debe coordinar:

- observación y estimación de estado;
- comparación contra consignas y región segura;
- arbitraje de objetivos y prioridades;
- límites y guardas;
- comandos de control autorizados;
- detección de desviaciones;
- contención, recuperación y criterios de reanudación;
- registro de decisiones y evidencia.

La homeostasis puede residir en varios módulos coordinados. Cada variable tendrá un único propietario de escritura o una política explícita de concurrencia. Los módulos que solo leen no podrán mutar el estado fuente.

### 5.1 Modelo integral

Definir el estado del organismo como:

`X(t) = [X_s(t), X_n(t), X_b(t), X_c(t)]^T`

Donde:

- (X_s): estado sensorial y de observación;
- (X_n): estado de modulación computacional;
- (X_b): estado electroquímico de la batería;
- (X_c): estado hidráulico/circulatorio.

Cada bloque es un vector tipado; sus componentes y unidades se extraerán del código o de la especificación física antes de fijar la dimensión final.

La dinámica general:

`dX/dt = f(X, u, d, theta)`

donde (u) son acciones de control autorizadas, (d) perturbaciones observables y (	heta) parámetros identificados con fuente y unidad. Para módulos discretos se usará una formulación en tiempo discreto y se declarará el paso temporal.

La condición de seguridad es:

`X(t) in Omega_safe`

`Omega_safe` será la intersección de restricciones por dominio, no una caja arbitraria. Incluirá límites físicos, hidráulicos, computacionales, integridad, frescura, autorización y capacidad. Las restricciones ND no se tratarán como satisfechas: cuando una condición crítica no pueda verificarse, el sistema bloqueará la transición correspondiente.

### 5.2 Separación entre magnitudes

| Magnitud | Dominio | Unidad |
|---|---|---|
| Concentración de vanadio | Electroquímico | mol/L o unidad validada |
| Temperatura de electrolito | Físico | K o °C con conversión explícita |
| Caudal | Hidráulico | m³/s o L/min |
| Voltaje | Eléctrico | V |
| Corriente | Eléctrico | A |
| Potencia | Eléctrico/hidráulico | W |
| Hormonas simuladas | Computacional | adimensional normalizado, salvo contrato distinto |
| Créditos virtuales | Computacional | `virtual_compute_credit` |
| RAM | Computacional | bytes |
| Latencia | Computacional | s o ms |

No se permite inferir unidades físicas a partir de valores entre 0 y 1.

## 6. Correspondencia con el código actual

### 6.1 `BateriaVanadioReal`

Ruta: `elite/MCX/OPTIMIZE/homeostasis.py`.

El código inspeccionado contiene:

- diccionarios `anolito` y `catolito` con valores normalizados;
- `inyectar_electrolitos`, que asigna especies usando valores de dopamina y cortisol;
- `calcular_nernst`, que usa esas señales como entradas del cálculo;
- `perdida` que decae por número de ciclos;
- `estado_bateria`, que combina el modelo con `estado_homeostatico`;
- flags `energia_ok`, `ejecucion` y `orders_allowed`.

**Clasificación:** modelo computacional conceptual con nomenclatura VRFB; no es simulador físico validado ni interfaz con hardware. El Nernst implementado no queda validado como potencial electroquímico porque sus entradas no son las concentraciones físicas requeridas. El parámetro de pérdida por ciclos no constituye una autodescarga calibrada.

### 6.2 Homeostasis en `MCX/OPTIMIZE/homeostasis.py`

Contiene umbrales de seguridad, cálculo de beta, GHK, softmax, Q-learning, LQR escalar y estado operativo. Estos elementos son funciones computacionales heterogéneas; su presencia no demuestra por sí sola estabilidad dinámica, control LQR multivariable ni homeostasis fisiológica.

La función `calcular_ghk` usa valores por defecto y permeabilidades codificadas. Su salida no debe mezclarse con la membrana de intercambio iónico de una VRFB: GHK modela potencial de membrana biológica bajo supuestos específicos, no la membrana electroquímica de la batería.

### 6.3 `ProcesadorEndocrino`

Ruta: `elite/REASON/procesador.py`.

Modela seis variables acotadas: oxitocina, dopamina, serotonina, cortisol, adrenalina y melatonina. Actualiza las variables con señales computacionales de sorpresa, gap e inercia, y persiste el estado mediante un sobre HMAC-SHA256, bloqueo y escritura atómica.

La ecuación comentada para cortisol es una dinámica de inspiración HPA. Los parámetros actuales son parámetros del modelo software; no son constantes fisiológicas calibradas ni medidas clínicas.

### 6.4 `VirtualVanadiumBattery` y `resource_governor`

Rutas:
- `elite/ENERGY/virtual_vanadium_battery.py`
- `elite/ENERGY/resource_governor.py`
- `elite/MSX/energy_ledger.py`

Son un presupuesto de recursos de cómputo virtual con depósitos operativos/adaptativos, límites, reservas, descarga/carga contable, idempotencia y reconstrucción desde ledger. Sus unidades son créditos computacionales, no energía electroquímica. Este plano puede inspirar el diseño de recursos del organismo, pero no sustituye el modelo VRFB.

### 6.5 Hallazgo de topología

La documentación arquitectónica actual de CatedralX clasifica ENERGY como infraestructura transversal y reconoce siete subsistemas funcionales. Esta especificación de nueve paneles es una vista biomimética complementaria; no reemplaza la clasificación canónica de sistemas, módulos y contratos.

## 7. Interfaces y contratos objetivo

Cada interfaz debe tener esquema versionado, productor, consumidor, propietario de estado, unidad, reloj, política de frescura, límites y comportamiento de error.

Contratos mínimos candidatos:

1. `SensoryObservation v1`: observación validada, fuente, timestamp, unidad y frescura.
2. `ModulatorState v1`: estado y salida de cada modulador, escala, confianza y límites.
3. `BatteryState v1`: inventario redox, SOC, voltaje, corriente, potencia, temperatura, modo y calidad de estimación.
4. `CirculationState v1`: caudal, presión, bomba, volumen, temperatura y estado de cada circuito.
5. `HomeostasisDecision v1`: desviaciones, restricciones evaluadas, modo, acción propuesta, autorización y razones de bloqueo.
6. `OrganismSnapshot v1`: snapshot coherente con timestamp, versión, procedencia y estados de los cuatro dominios.

Un contrato puede existir antes que su productor o consumidor; en ese caso su estado es C, no integrado.

## 8. Modos, fallos y recuperación

Estados globales objetivo:

- `INITIALIZING`
- `NORMAL`
- `CONSERVATIVE`
- `DEFENSIVE`
- `REST`
- `FAULT`
- `ISOLATED`
- `RECOVERY_PENDING`

No todos los estados aplican a cada subsistema. Cada transición tendrá precondiciones y evidencia.

Reglas fail-closed:

- sensor inválido, obsoleto o sin unidad: bloquear el uso de esa señal;
- integridad o firma inválida: rechazar estado;
- estado de carga o caudal desconocido cuando sea crítico: no asumir reserva;
- sobretemperatura, presión/caudal fuera de límites o fallo de bomba: aislar según política física;
- ledger corrupto o saldo inconsistente: bloquear consumo virtual;
- desacuerdo entre estimadores: degradar o bloquear según criticidad;
- ninguna recuperación automática sin condición de salida verificable.

La carga de la VRFB es una transición electroquímica. El reposo es circuito abierto/relajación. La recuperación computacional es otro proceso y no debe recibir el mismo significado.

## 9. Ficha técnica de la VRFB

Los campos siguientes empiezan como ND hasta obtener evidencia:

| Propiedad | Símbolo | Unidad | Evidencia necesaria |
|---|---|---|---|
| Capacidad nominal | (C_n) | Ah o kWh | Diseño, datos de fabricante o ensayo |
| Estado de carga | SOC | % | Inventario redox y método de estimación |
| Voltaje de celda/stack | (V) | V | Número de celdas y medición/modelo validado |
| Corriente | (I) | A | Sensor o especificación |
| Potencia | (P) | W | (V I), convención de signos |
| Caudal anolito/catolito | (Q_a,Q_c) | L/min o m³/s | Sensor/curva y calibración |
| Temperatura | (T) | °C/K | Sensor y ubicación |
| Reserva energética | (E_r) | Wh/kWh | SOC y capacidad validada |
| Desequilibrio | (Delta SOC) o métrica definida | definida por contrato | Método de estimación y umbral justificado |
| Recuperación | (t_{rec}) | s/min | Ensayo de perturbación y criterio de retorno |
| Protección ante fallos | — | estados/umbrales | Especificación de seguridad y pruebas |

No rellenar los campos con valores ficticios ni copiar valores por defecto de clases computacionales.

## 10. Programa de investigación y criterios de salida

| Orden | Trabajo | Producto verificable | Criterio de salida |
|---|---|---|---|
| 1 | Anatomía del código | Inventario de atributos, métodos, imports, productores y consumidores | Rutas y símbolos con SHA |
| 2 | Modelo energético | Variables, unidades, ecuaciones y parámetros físicos | Dimensionalidad y balances revisados |
| 3 | Homeostasis | Restricciones, modos, estabilidad y transiciones | Pruebas de invariantes y perturbaciones |
| 4 | Corazón | Modelo de dos circuitos y control de caudal | Balances y pruebas hidráulicas/simulación |
| 5 | Seis moduladores | Interfaces, escalas y contratos | Pruebas de contrato e interacción |
| 6 | Integración | Grafo de flujo con dirección y propietarios de estado | Integración reproducible y trazas |
| 7 | Simulación | Escenarios normales, extremos, fallos y recuperación | Resultados repetibles, métricas y límites |

### Pruebas mínimas

- conservación de masa por especie y depósito;
- balance de carga conforme a Faraday;
- consistencia dimensional de todas las ecuaciones;
- coherencia de potenciales y polaridad en carga/descarga;
- reposo sin corriente externa;
- independencia de circuitos anolito/catolito;
- respuesta a pérdida de caudal, fallo de bomba y temperatura fuera de rango;
- saturación y estabilidad de moduladores;
- ausencia de mezcla de unidades físicas y créditos virtuales;
- rechazo de estados desconocidos o corruptos;
- replay/idempotencia en ledger y transacciones;
- recuperación solo tras verificar sus precondiciones.

No se afirmará estabilidad a partir de una gráfica atractiva. Deben definirse equilibrio, perturbación, función de Lyapunov o criterio equivalente cuando proceda, dominio de validez, condiciones iniciales y parámetros identificados.

## 11. Regla de certificación

Un panel solo puede elevarse a:

- **Implementado:** hay módulo y comportamiento localizado.
- **Conectado:** hay productor-consumidor y ruta ejecutable.
- **Validado:** hay pruebas reproducibles asociadas al SHA.
- **Operativo:** hay evidencia de runtime del entorno y periodo.
- **Físico:** hay hardware, instrumentación, calibración y evidencia experimental.

La documentación no sustituye ninguna de estas pruebas. No se atribuye hardware VRFB, bombas físicas ni ejecución electroquímica al repositorio por la existencia de clases con nombres biomiméticos.

## 12. Referencias internas inspeccionadas

- `elite/MCX/OPTIMIZE/homeostasis.py`
- `elite/REASON/procesador.py`
- `elite/ENERGY/virtual_vanadium_battery.py`
- `elite/ENERGY/resource_governor.py`
- `elite/MSX/energy_ledger.py`
- `elite/PERCEIVE/bunker.py`
- `docs/ARQUITECTURA_CIBER_BIOLOGICA.md`
- `docs/CONTRATO_ARQUITECTONICO.md`
- `tests/test_sensory_homeostasis_contract.py`

**Límite de esta versión:** esta especificación fija arquitectura, semántica y criterios de evidencia. No afirma que la VRFB física, el corazón circulatorio o los seis moduladores estén implementados ni conectados. No modifica comportamiento de runtime.
