"""Insulina, Glucagón y el Libro de Resultados (Ledger).

Gestiona el libro contable de las ganancias y pérdidas. Registra la energía
ingresada (beneficio), calcula métricas de rendimiento (Sharpe, Drawdown)
y autoriza el gasto metabólico adaptativo (consumo de créditos) solo después
de que FEX valide un resultado real observado.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Sequence
from .mental import estado_mental
from .poder_real import ratio_btc_oro
from .sentiment_engine import analizar_sentimiento
from .entropia import entropia
from .resico import resistencia
from .system_entropy import limite_degradacion, orden_sostenido, tasa_entropia


def ledger_path() -> Path:
    return Path(os.environ.get("CATEDRALX_LEDGER_PATH", str(Path.home()/".local/state/chalamandra/catedralx/ledger.jsonl"))).expanduser()

def registrar_resultado(record: dict, path: str | Path | None = None) -> Path:
    target = Path(path).expanduser() if path else ledger_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    safe = dict(record)
    safe["orders_executed_by_this_module"] = False
    with target.open("a", encoding="utf-8") as f:
        f.write(json.dumps(safe, ensure_ascii=False, allow_nan=False) + "\n")
    return target


# Backward-compatible financial metrics retained alongside the append-only ledger.
def rendimiento_porcentaje(precio_entrada: float, precio_salida: float) -> float:
    """Return percentage return between entry and exit prices."""
    if precio_entrada <= 0:
        raise ValueError("El precio de entrada debe ser positivo")
    return ((precio_salida - precio_entrada) / precio_entrada) * 100


def pnl(precio_entrada: float, precio_salida: float, tamano: float = 1.0) -> float:
    """Return absolute profit/loss for the supplied position size."""
    return (precio_salida - precio_entrada) * tamano


def tasa_acierto(operaciones_exitosas: int, total_operaciones: int) -> float:
    """Return the percentage of profitable operations."""
    if total_operaciones <= 0:
        return 0.0
    return (operaciones_exitosas / total_operaciones) * 100


def rendimiento_esperado(
    tasa_acierto_pct: float, ganancia_promedio: float, perdida_promedio: float
) -> float:
    """Return expected value per operation using win rate and average outcomes."""
    p_ganar = tasa_acierto_pct / 100.0
    p_perder = 1.0 - p_ganar
    return (p_ganar * ganancia_promedio) - (p_perder * perdida_promedio)


def factor_profit(ganancias: Sequence[float], perdidas: Sequence[float]) -> float:
    """Return gross profits divided by gross losses."""
    suma_ganancias = sum(g for g in ganancias if g > 0)
    suma_perdidas = abs(sum(p for p in perdidas if p < 0))
    if suma_perdidas == 0:
        return float("inf") if suma_ganancias > 0 else 0.0
    return suma_ganancias / suma_perdidas


def maximo_drawdown(precios: Sequence[float]) -> float:
    """Return the maximum peak-to-trough drawdown in percentage points."""
    if len(precios) < 2:
        return 0.0
    maximo = precios[0]
    peor_caida = 0.0
    for precio in precios:
        if precio > maximo:
            maximo = precio
        caida = ((maximo - precio) / maximo) * 100
        if caida > peor_caida:
            peor_caida = caida
    return peor_caida


def sharpe_ratio(
    rendimientos: Sequence[float], tasa_sin_riesgo: float = 0.0
) -> float:
    """Return excess mean return divided by population standard deviation."""
    import statistics

    if len(rendimientos) < 2:
        return 0.0
    media = statistics.mean(rendimientos)
    desviacion = statistics.pstdev(rendimientos)
    if desviacion == 0:
        return 0.0
    return (media - tasa_sin_riesgo) / desviacion


def _outcome_ya_registrado(feedback_path, prediction_id, horizon, outcome):
    """True si FEX ya anclo el mismo outcome; conflict si difiere."""
    from datetime import datetime

    target = Path(feedback_path).expanduser()
    if not target.exists():
        return False

    def same_time(a, b):
        try:
            da = datetime.fromisoformat(str(a).replace("Z", "+00:00"))
            db = datetime.fromisoformat(str(b).replace("Z", "+00:00"))
            return da == db
        except Exception:
            return str(a) == str(b)

    for line in target.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except Exception:
            continue
        if not isinstance(record, dict):
            continue
        if record.get("record_type") != "outcome":
            continue
        if record.get("prediction_id") != prediction_id:
            continue

        stored = record.get("outcome") if isinstance(record.get("outcome"), dict) else {}
        stored_horizon = record.get("horizon") or stored.get("horizon")
        if stored_horizon != horizon:
            continue

        stored_price = stored.get("observed_price")
        incoming_price = outcome.get("observed_price")
        if not isinstance(stored_price, (int, float)) or not isinstance(incoming_price, (int, float)):
            raise ValueError("conflict: outcome existente sin precio comparable")
        if abs(float(stored_price) - float(incoming_price)) > 1e-12:
            raise ValueError("conflict: outcome existente difiere en observed_price")
        if stored.get("source") != outcome.get("source"):
            raise ValueError("conflict: outcome existente difiere en source")
        if not same_time(stored.get("observed_at"), outcome.get("observed_at")):
            raise ValueError("conflict: outcome existente difiere en observed_at")

        if "neutral_threshold_pct" in outcome and "neutral_threshold_pct" in stored:
            if abs(float(stored["neutral_threshold_pct"]) - float(outcome["neutral_threshold_pct"])) > 1e-12:
                raise ValueError("conflict: outcome existente difiere en neutral_threshold_pct")

        return True

    return False

def financiar_analisis_adaptativo(
    *,
    prediction_id: str,
    horizon: str,
    outcome: dict,
    feedback_path: str | Path,
    amount: float | None = None,
) -> dict:
    """Authorize OPTIMIZE adaptive analysis only after FEX validates an observed outcome.

    FEX validates prediction linkage, source, observed timestamps and elapsed
    horizon before the adaptive reserve can be debited. Predictions, signals
    and hypothetical outcomes cannot reach the governor through this function.
    The stable cycle ID prevents a second debit for the same prediction/horizon.
    """
    from ENERGY.resource_governor import consume_adaptive_budget
    from FEX.FEEDBACK.feedback_loop import registrar_resultado as fex_registrar_outcome

    if not isinstance(prediction_id, str) or not prediction_id.strip():
        raise ValueError("prediction_id requerido")
    if not isinstance(horizon, str) or not horizon.strip():
        raise ValueError("horizon requerido")
    if not isinstance(feedback_path, (str, Path)) or not str(feedback_path).strip():
        raise ValueError("feedback_path explícito requerido")
    if not isinstance(outcome, dict):
        raise ValueError("outcome debe ser un objeto")

    # 1. FEX valida y ancla el outcome real.
    #    Si ya existia el mismo outcome, el reintento continua hacia ENERGY.
    #    Si existia uno distinto, es conflict y NO hay gasto.
    try:
        fex_registrar_outcome(
            prediction_id,
            {**outcome, "horizon": horizon},
            path=feedback_path,
        )
        fex_outcome_status = "applied"
    except ValueError as exc:
        if "Ya existe un resultado etiquetado" not in str(exc):
            raise
        if not _outcome_ya_registrado(feedback_path, prediction_id, horizon, outcome):
            raise
        fex_outcome_status = "skipped_idempotent"

    # 2. Solo despues de FEX, OPTIMIZE solicita consumo presupuestario.
    #    FEX es verdad de outcome. ENERGY es verdad de creditos.
    cycle_id = f"mcx-outcome:{prediction_id}:{horizon}"

    # 3. Consumo presupuestario adaptativo.
    receipt, snapshot, ledger_record = consume_adaptive_budget(
        cycle_id, amount=amount
    )

    return {
        "status": "ADAPTIVE_ANALYSIS_AUTHORIZED",
        "prediction_id": prediction_id,
        "horizon": horizon,
        "cycle_id": cycle_id,
        "unit": "virtual_compute_credit",
        "fex_outcome_validated": True,
        "fex_outcome_status": fex_outcome_status,
        "credits_spent": receipt.amount,
        "adaptive_balance": receipt.balance,
        "ledger_sequence": ledger_record["sequence"],
        "ledger_record_hash": ledger_record["record_hash"],
        "orders_created": False,
        "orders_executed": False,
    }


def contexto_homeostatico_mcx() -> dict[str, object]:
    """Unified OPTIMIZE entry point connecting mental, resico, entropia, poder_real, sentiment_engine and system_entropy."""
    return {
        "estado_mental": estado_mental,
        "resistencia": resistencia,
        "entropia": entropia,
        "ratio_btc_oro": ratio_btc_oro,
        "analizar_sentimiento": analizar_sentimiento,
        "tasa_entropia": tasa_entropia,
        "orden_sostenido": orden_sostenido,
        "limite_degradacion": limite_degradacion,
    }
