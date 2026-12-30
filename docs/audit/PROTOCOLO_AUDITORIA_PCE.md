# Protocolo de auditoria PCE v1.0

Tres ejes independientes. Ninguno compensa a otro.
No se calcula promedio ni puntuacion unica.

## P: Profundidad de examen (ordinal, no promediable)
1 Identificacion
2 Existencia
3 Configuracion
4 Funcionamiento
5 Validacion funcional
6 Integracion
7 Analisis estructural
8 Seguridad y resiliencia
9 Rendimiento y comportamiento bajo carga
10 Verificacion integral y certificacion

## C: Cobertura (vector por dimension)
C = elementos examinados / elementos identificados en el alcance.
Dimensiones: archivos, funciones, dependencias, flujos,
datos y estados, configuracion y permisos, pruebas y fallo.
El denominador se congela con universe_id, commit y manifiesto.
Sin denominador declarado no hay cobertura valida.

## E: Evidencia por afirmacion
E0 Sin evidencia
E1 Diseno o afirmacion documentada
E2 Existencia comprobada
E3 Configuracion comprobada
E4 Funcionamiento reproducido
E5 Validacion independiente y escenarios adversos

## Reglas
- Ninguna profundidad compensa cobertura insuficiente.
- Ninguna cobertura compensa evidencia debil.
- La evidencia no se transfiere entre componentes ni dependencias.
- El E de una conclusion no supera el E minimo de sus premisas.
- Lo no examinado es UNKNOWN con E0.
- Resultado y evidencia son campos distintos:
  result en CONFIRMED, REFUTED, PARTIAL, UNKNOWN.
- evidence_reference exige repo, commit, ruta y hash,
  o comando exacto con hash de salida, fecha y entorno.

## Puertas minimas de certificacion
Existe: P2, E2.
Configurado: P3, E3.
Funciona: P5, E4.
Integrado: P6, E4.
Seguro o resiliente: P8, E5.
Certificado: P10, E5, todas las dimensiones del alcance.

## Registro por afirmacion
audit_id, claim_id, claim_text, repository, commit, scope,
universe_id, depth_level, coverage por dimension,
evidence_level, evidence_reference, result, depends_on,
limitations, supersedes.

## Versionado
Cambiar una definicion exige nueva version de este documento
y tabla de migracion. Ninguna entrega redefine etiquetas.
