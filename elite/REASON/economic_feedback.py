"""Motor de Creación y Retención de Valor (Metabolismo Económico).

Distribuye el excedente económico: reinversión (Anolito), reservas (Catolito),
commons y surplus compartido. Cierra el ciclo del Circuito Cerrado,
convirtiendo el beneficio en recursos biológicos para el siguiente ciclo.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any

DEFAULT_ALLOCATION = {"reinvestment": 0.50, "commons": 0.20, "reserves": 0.20, "shared_surplus": 0.10}

def _nonnegative_finite(name: str, value: float) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} debe ser un número finito no negativo.")
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} debe ser un número finito no negativo.") from exc
    if not math.isfinite(parsed) or parsed < 0:
        raise ValueError(f"{name} debe ser un número finito no negativo.")
    return parsed

_PERIOD_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def evaluate_economic_cycle(
    *,
    revenue_received: float,
    operating_costs: float,
    obligations: float,
    fair_compensation: float,
    currency: str,
    period: str,
    allocation: dict[str, float] | None = None,
    trace_id: str | None = None,
) -> dict[str, Any]:
    """Calculate a proposed surplus allocation; it never moves money."""
    if not isinstance(currency, str) or not currency.strip():
        raise ValueError("currency es obligatoria (por ejemplo, MXN o USD).")
    if not isinstance(period, str) or not _PERIOD_RE.match(period.strip()):
        raise ValueError("period debe tener formato YYYY-MM (por ejemplo, 2026-10).")
    if trace_id is not None:
        if not isinstance(trace_id, str) or not re.match(r"^[0-9a-f]{32}$", trace_id) or trace_id == "0" * 32:
            raise ValueError("trace_id debe ser un W3C trace ID hexadecimal de 32 caracteres.")
    revenue = _nonnegative_finite("revenue_received", revenue_received)
    costs = _nonnegative_finite("operating_costs", operating_costs)
    obligations_value = _nonnegative_finite("obligations", obligations)
    compensation = _nonnegative_finite("fair_compensation", fair_compensation)
    rates = dict(DEFAULT_ALLOCATION if allocation is None else allocation)
    expected = set(DEFAULT_ALLOCATION)
    if set(rates) != expected:
        raise ValueError("allocation debe definir exactamente: reinvestment, commons, reserves, shared_surplus.")
    parsed_rates = {key: _nonnegative_finite(f"allocation.{key}", value) for key, value in rates.items()}
    if any(rate > 1 for rate in parsed_rates.values()):
        raise ValueError("Cada tasa de asignación debe estar entre 0 y 1.")
    if not math.isclose(sum(parsed_rates.values()), 1.0, rel_tol=0.0, abs_tol=1e-9):
        raise ValueError("Las tasas de asignación deben sumar exactamente 1.")
    net_surplus = revenue - costs - obligations_value - compensation
    distributable = max(0.0, net_surplus)
    allocations = {key: round(distributable * rate, 2) for key, rate in parsed_rates.items()}
    allocations["reinvestment"] = round(allocations["reinvestment"] + round(distributable - sum(allocations.values()), 2), 2)
    result = {
        "schema_version": "1.0",
        "trace_id": trace_id,
        "status": "surplus_available" if net_surplus > 0 else ("break_even" if math.isclose(net_surplus, 0.0, abs_tol=0.005) else "deficit"),
        "currency": currency.strip().upper(), "period": period.strip(),
        "basis": "verified_received_revenue_minus_costs_obligations_and_fair_compensation",
        "revenue_received": round(revenue, 2), "operating_costs": round(costs, 2),
        "obligations": round(obligations_value, 2), "fair_compensation": round(compensation, 2),
        "net_surplus_before_allocation": round(net_surplus, 2), "distributable_surplus": round(distributable, 2),
        "allocation_rates": parsed_rates, "proposed_allocation": allocations,
        "allocation_reconciles": math.isclose(sum(allocations.values()), distributable, rel_tol=0.0, abs_tol=0.01),
        "policy_status": "illustrative_defaults_require_human_approval" if allocation is None else "user_supplied_rates_require_human_approval",
        "value_created_measurement": "not_provided", "social_impact_measurement": "not_provided",
        "money_moved": False, "payments_executed": False, "accounting_advice": False,
    }
    # Sello criptográfico: hash de todo el resultado excepto el propio hash.
    canonical = json.dumps(
        {k: v for k, v in result.items() if k != "economic_feedback_hash"},
        sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")
    result["economic_feedback_hash"] = hashlib.sha256(canonical).hexdigest()
    return result
