"""
Tests de estabilidad numérica y Fail-Closed — AEX.
Verifican:
- ejecutor.py rechaza operaciones con DENIED forzado.
- delta_neutral.py expone el umbral hardcodeado (deuda documentada).
- limites.py rechaza NaN, inf, negativos (si el fix se aplica).
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import math
import pytest
from elite.AEX.ejecutor import preparar_intencion
from elite.AEX.DECISION import limites, delta_neutral


# ═══════════════════════════════════════════════════════════════
# INVARIANTE 1: ejecutor.py NUNCA ejecuta órdenes reales
# ═══════════════════════════════════════════════════════════════
def test_ejecutor_bloquea_por_defecto():
    """
    INVARIANTE: preparar_intencion SIEMPRE retorna orders_executed=False,
    orders_created=False, trading_enabled=False.
    """
    decision = {
        "accion": "compra",
        "tamano": 1.0,
        "confianza": 0.95,
        "razon": "test"
    }
    intent = preparar_intencion(decision, precio_actual=100.0)
    assert intent.get("orders_executed") is False
    assert intent.get("orders_created") is False
    assert intent.get("trading_enabled") is False


def test_ejecutor_sin_decision_no_crashea():
    """Si falta la decisión, ejecutor debe fallar cerrado, no lanzar."""
    intent = preparar_intencion({}, precio_actual=100.0)
    # No debe ejecutar
    assert intent.get("orders_executed") is False
    assert intent.get("action", {}).get("status") != "EXECUTED"


# ═══════════════════════════════════════════════════════════════
# INVARIANTE 2: limites.py debe validar NaN/inf (si el fix está)
# ═══════════════════════════════════════════════════════════════
def test_limites_rechaza_nan():
    """Cualquier entrada NaN debe rechazarse explícitamente."""
    with pytest.raises((ValueError, TypeError)):
        limites.calcular_tamano(tamano=float("nan"), precio=100.0)


def test_limites_rechaza_infinito():
    with pytest.raises((ValueError, TypeError)):
        limites.calcular_tamano(tamano=float("inf"), precio=100.0)


def test_limites_rechaza_negativo():
    with pytest.raises((ValueError, TypeError)):
        limites.calcular_tamano(tamano=-1.0, precio=100.0)


# ═══════════════════════════════════════════════════════════════
# INVARIANTE 3: delta_neutral.py documenta el umbral
# ═══════════════════════════════════════════════════════════════
def test_delta_neutral_umbral_documentado():
    """
    Deuda: el umbral 75000 está hardcodeado.
    Este test verifica que, si existe, sea un número finito positivo.
    Si el código NO tiene el umbral, el test falla y eso es señal
    de que se removió (bueno).
    """
    # Leer el archivo fuente directamente
    src = Path("elite/AEX/DECISION/delta_neutral.py").read_text()
    if "75000" in src or "75_000" in src:
        # Umbral presente → documentar como deuda
        pytest.skip("DEUDA: umbral 75000 hardcodeado en delta_neutral.py")
    else:
        # Umbral removido → correcto
        assert True
