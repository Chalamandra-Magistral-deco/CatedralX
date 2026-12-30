# CUT-015 — Checklist runtime

- [ ] 1. Detener / simular ausencia de elite/REASON/orchestrator
- [ ] 2. Verificar si AEX sigue respondiendo
- [ ] 3. Verificar si DSX mantiene defensa
- [ ] 4. Verificar si ENERGY no se descontrola
- [ ] 5. Verificar si FEX / feedback_loop no rompe
- [ ] 6. Verificar si dispatch_agents / nexus asume o degrada
- [ ] 7. Confirmar entrada a SAFE / modo degradado
- [ ] 8. Confirmar reconciliación al volver orchestrator
- [ ] 9. Registrar logs, timestamp, HEAD, tree
- [ ] 10. Re-ejecutar corte V3 y comparar métricas

## Resultado esperado
- Si hay fallback real: severidad_operativa = MITIGADO / CONFIRMADO
- Si no hay fallback: severidad_operativa = CRITICO_CONFIRMADO
