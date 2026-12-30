#!/usr/bin/env python3
"""Main reasoning loop: reads PERCEIVE and writes the shared Cathedral state."""

import json
import math
import time
import uuid
from typing import Any

import numpy as np
from ENERGY.resource_governor import consume_cycle_budget, operational_reserve_ok
from DSX.DEFENSE import defense
from DSX.DEFENSE.guards import (
    cognitive_execution_guard,
    final_execution_guard,
    verificar_autorizacion_ejecucion,
    vrfb_brake_guard,
)
from FEX.FEEDBACK.feedback_loop import resumir_memoria_decisiones
from PERCEIVE.api_pulse import validate_snapshot_payload
from PERCEIVE.data_feeder import snapshot_path as rsx_snapshot_path

from . import anharmonic, cerebellum, free_energy, geometry, gyroscope, hurst_analyzer, mental_power
from .dynamic_constraints import DynamicConstraintInputs, evaluate_dynamic_constraints
from .economic_feedback import evaluate_economic_cycle
from .financial_engine import analyze_financial_market
from .hamiltonian import HamiltonianEngine
from OPTIMIZE.homeostasis import BateriaVanadioReal
from OPTIMIZE.vrfb_tank_hal import MockVRFBTankHAL
from .active_inference import ActiveInferenceEngine
from OPTIMIZE.procesador import TransductorEndocrino
from .report_composition import build_cognitive_report
from .schemas import CathedralState, SensoryInput
from .cognitive_state import calcular_triada_temporal
from .neurotransmisores import flujo_neto
from OPTIMIZE.state_paths import canonical_state_path

SNAPSHOT_PATH = rsx_snapshot_path()  # CANONICO RSX desde data_feeder - consolidado Paso2
HAMILTONIAN_PROTECTION_LIMIT = 45.0


def construir_neurovector(
    gyro: dict[str, Any],
    geo: dict[str, Any],
    hurst: float,
    energia_libre: float,
) -> list[float]:
    """Build a compact state vector from the repository's dict-based outputs."""
    señal = geo.get("señal_combinada", "lateral")
    señal_valor = {"compra": 1.0, "venta": -1.0}.get(señal, 0.0)
    return [
        float(gyro.get("omega", 0.0)),
        float(gyro.get("precesion", 0.0)),
        float(gyro.get("estabilidad", 0.5)),
        señal_valor,
        float(hurst),
        float(energia_libre),
    ]




def _build_economic_feedback(fex_report: dict | None) -> dict[str, Any]:
    """Construye el feedback económico desde el reporte FEX si contiene datos verificables."""
    if not isinstance(fex_report, dict):
        return {
            "status": "not_evaluated",
            "reason": "verified_business_ledger_not_provided",
            "money_moved": False,
            "payments_executed": False,
        }
    econ = fex_report.get("economic_data")
    if not isinstance(econ, dict):
        return {
            "status": "not_evaluated",
            "reason": "economic_data_not_present_in_fex_report",
            "money_moved": False,
            "payments_executed": False,
        }
    try:
        result = evaluate_economic_cycle(
            revenue_received=float(econ.get("revenue_received", 0)),
            operating_costs=float(econ.get("operating_costs", 0)),
            obligations=float(econ.get("obligations", 0)),
            fair_compensation=float(econ.get("fair_compensation", 0)),
            currency=str(econ.get("currency", "MXN")),
            period=str(econ.get("period", "2026-10")),
            trace_id=fex_report.get("trace_id"),
        )
        result["money_moved"] = False
        result["payments_executed"] = False
        return result
    except (ValueError, TypeError) as exc:
        return {
            "status": "blocked",
            "reason": f"economic_feedback_error: {type(exc).__name__}",
            "money_moved": False,
            "payments_executed": False,
        }

class Orchestrator:
    def __init__(self, fex_report_provider: Any = None, tank_hal: Any = None) -> None:
        # FEX evidence must come from an explicit provider; never fabricate governance metrics.
        self.fex_report_provider = fex_report_provider
        state_path = canonical_state_path()
        self.transductor = TransductorEndocrino(output_path=state_path)
        self.ultimo_fe = 0.0
        self._gyro_filter_state = None
        # Bounded process-local context. No persistent learning or parameter updates.
        self._regime_history: list[str] = []
        self._decision_history: list[str] = []
        self.hamiltonian_engine = HamiltonianEngine()
        self._ultimo_ciclo_ts: float | None = None
        self.bateria_vrfb = BateriaVanadioReal(
            tank_hal=MockVRFBTankHAL() if tank_hal is None else tank_hal
        )
        self.active_inference_engine = ActiveInferenceEngine()

    def _leer_snapshot_percibido(self) -> dict[str, Any]:
        try:
            return json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def _construir_sensory_input(
        self,
        datos_percibidos: dict[str, Any],
        freshness: dict[str, Any] | None = None,
    ) -> SensoryInput:
        """Build sensory input through the canonical PERCEIVE contract."""
        from PERCEIVE.percepcion import from_snapshot

        return from_snapshot(datos_percibidos, self.ultimo_fe, freshness=freshness)

    def ejecutar_ciclo(
        self, entrada: SensoryInput, cycle_id: str | None = None
    ) -> CathedralState:
        """Run one financial-analysis cycle and persist only its canonical state."""
        cycle_id = cycle_id or str(uuid.uuid4())

        # Hook opt-in de bus físico I2C/UART (CATEDRALX_BUS != mock).
        try:
            import os as _os
            if _os.getenv("CATEDRALX_BUS", "mock").strip().lower() != "mock":
                from PERCEIVE.bus_hal import make_bus as _make_bus
                from PERCEIVE.sensors import leer_estimulo_bus as _leer_bus
                _bus = _make_bus()
                _stim = _leer_bus(_bus)
                _bus.close()
                if _stim["trpv1_respuesta_hill"] > entrada.trpv1_dolor:
                    entrada.trpv1_dolor = float(_stim["trpv1_respuesta_hill"])
                if _stim["bdnf_plasticidad"] < entrada.bdnf_plasticidad:
                    entrada.bdnf_plasticidad = float(_stim["bdnf_plasticidad"])
                if entrada.bdnf_plasticidad < 0.3:
                    entrada.plasticidad_bloqueada = True
        except Exception:
            pass  # bus físico ausente o error -> sigue con datos de mercado

        raw_prices = list(entrada.precio_historico)
        current = float(entrada.precio_actual)
        if not math.isfinite(current) or current <= 0:
            raise ValueError("precio_actual debe ser positivo y finito.")
        if raw_prices and raw_prices[-1] != current:
            raw_prices.append(current)

        # Financial validation happens before any cognitive state is advanced or saved.
        financial = analyze_financial_market(raw_prices)
        allowed_constraint_keys = set(DynamicConstraintInputs.__dataclass_fields__)
        supplied_constraints = entrada.dynamic_constraints
        if not isinstance(supplied_constraints, dict):
            supplied_constraints = {}
        unknown_constraint_keys = sorted(set(supplied_constraints) - allowed_constraint_keys)
        constraints_report: dict[str, Any]
        if unknown_constraint_keys:
            constraints_report = {
                "state": "RESTRICCIONES_NO_VERIFICADAS",
                "growth_allowed": False,
                "entropy_constraint_ok": False,
                "feedback_constraint_ok": False,
                "scale_constraint_ok": False,
                "issues": ["CLAVES_DE_RESTRICCION_DESCONOCIDAS"],
                "missing_metrics": [],
                "invalid_metrics": unknown_constraint_keys,
                "automatic_recalibration": False,
                "automatic_modularization": False,
            }
        else:
            constraints_report = evaluate_dynamic_constraints(
                DynamicConstraintInputs(**supplied_constraints)
            )
        measured_breach = any(issue in constraints_report["issues"] for issue in (
            "MANTENIMIENTO_ENTROPICO", "FRENO_DINAMICO",
            "MODULARIZAR_O_REDUCIR_EXPOSICION", "DATOS_INVALIDOS",
            "CLAVES_DE_RESTRICCION_DESCONOCIDAS",
        ))
        if measured_breach:
            financial["risk_flags"] = list(financial.get("risk_flags", []))
            if "dynamic_hard_constraint" not in financial["risk_flags"]:
                financial["risk_flags"].append("dynamic_hard_constraint")
            financial["signal"] = "hold"
            financial["combined_signal"] = "lateral"
            financial["signal_strength"] = 0.0
            financial["regime"] = "DYNAMIC_CONSTRAINT_HOLD"
            financial["decision_reason"] = (
                "Restricción dinámica dura activada; crecimiento bloqueado y requiere revisión."
            )
        prices = [float(value) for value in raw_prices]
        gap = float(entrada.gap)
        inertia = float(entrada.inercia)
        if not math.isfinite(gap) or not math.isfinite(inertia):
            raise ValueError("gap e inercia deben ser valores finitos.")

        h_val = hurst_analyzer.hurst_exponent(prices)
        cr_val, score_anarmonico = anharmonic.analyze(prices)
        giro = gyroscope.gyro_state(prices, self._gyro_filter_state)
        self._gyro_filter_state = giro.pop("_estado_filtro", None)
        if giro.get("bloqueo_tactico") and financial.get("signal") != "hold":
            financial["risk_flags"] = list(financial.get("risk_flags", []))
            if "hurst_no_trend_hold" not in financial["risk_flags"]:
                financial["risk_flags"].append("hurst_no_trend_hold")
            financial["signal"] = "hold"
            financial["combined_signal"] = "lateral"
            financial["signal_strength"] = 0.0
            financial["regime"] = f"HURST_{giro.get('fase', 'CAOS')}_HOLD"
            financial["decision_reason"] = (
                "Bloqueo táctico por régimen Hurst sin tendencia fuerte."
            )

        volatility = float(np.std(np.diff(np.log(np.maximum(prices[-20:], 1e-12)))) if len(prices) > 20 else 0.01)
        retorno = float(np.log(max(prices[-1], 1e-12) / max(prices[-2], 1e-12))) if len(prices) > 1 else 0.0
        
        # --- CUÁNTICA (Futuro): Inferencia Activa ---
        retornos_recientes = list(np.diff(np.log(np.maximum(prices[-20:], 1e-12)))) if len(prices) > 20 else [-0.01, 0.01]
        precio_previo = prices[-2] if len(prices) > 1 else current
        try:
            diag_cuantico = self.active_inference_engine.inferir_detallado(
                retornos_recientes=retornos_recientes,
                precio_actual=current,
                precio_previo=precio_previo,
            )
            sorpresa_cuantica = diag_cuantico.surprise
            fe_cuantica = diag_cuantico.variational_free_energy
        except Exception:
            sorpresa_cuantica = 0.0
            fe_cuantica = 0.0

        fe = free_energy.free_energy(
            prediccion_tendencia=0.5 + (h_val - 0.5),
            realidad_gap=abs(gap),
            inercia_observada=inertia,
            retorno_actual=retorno,
            coherencia_previa=max(0.0, 1.0 - self.ultimo_fe / 20.0),
        )
        self.ultimo_fe = fe

        direction = 1.0 if prices[-1] > prices[0] else -1.0 if prices[-1] < prices[0] else 0.0
        # The legacy qubit uses random sampling. Keep its diagnostic role but
        # use deterministic argmax in the canonical cycle so repeated analyses
        # of identical data do not persist different legacy labels.
        legacy_decision = cerebellum.colapsar_qubit_determinista(
            fuerza_tendencia=abs(h_val - 0.5) * 2.0,
            fuerza_rango=score_anarmonico,
            direccion=direction,
            cortisol=0.3,
        )
        legacy_confidence = round(max(abs(h_val - 0.5) * 2.0, score_anarmonico), 4)
        cognitive_load = mental_power.evaluate_stress(0.3, fe)
        hamiltonian = self.hamiltonian_engine.compute(
            {
                "volatilidad_local": volatility,
                "gap": gap,
                "sentimiento_riesgo": cognitive_load,
            }
        )

        # --- TRÍADA TEMPORAL Y FLUJO NEURAL ---
        # Extraemos las hormonas actuales del torrente sanguíneo (procesador)
        recargar = getattr(self.transductor, "recargar_desde_disco", None)
        if callable(recargar):
            recargar()
        estado_hormonal = self.transductor.leer_estado_actual().get("concentracion_actual", {})
        
        # La Conciencia Fractal (Hurst) inyecta dopamina o cortisol
        if h_val < 0.5:
            # H < 0.5 -> Estrés / Cortisol alto
            estado_hormonal["cortisol_C"] = min(1.0, estado_hormonal.get("cortisol_C", 0.3) + 0.1)
            estado_hormonal["dopamina_D"] = max(0.0, estado_hormonal.get("dopamina_D", 0.5) - 0.1)
        elif h_val > 0.5:
            # H > 0.5 -> Euforia / Dopamina alta
            estado_hormonal["dopamina_D"] = min(1.0, estado_hormonal.get("dopamina_D", 0.5) + 0.1)
            estado_hormonal["cortisol_C"] = max(0.0, estado_hormonal.get("cortisol_C", 0.3) - 0.1)
        
        # --- CORAZÓN VRFB (Batería de Vanadio) ---
        # La batería se recarga/descarga con la química del ciclo
        # H63_CORRIENTE_DERIVADA
        import time as _t63
        _ahora = _t63.monotonic()
        _dt_s = 0.0 if self._ultimo_ciclo_ts is None else max(
            0.0, min(_ahora - self._ultimo_ciclo_ts, 3600.0))
        self._ultimo_ciclo_ts = _ahora
        _sig = str((financial or {}).get('signal', 'hold')).lower()
        _str = float((financial or {}).get(
            'signal_strength', (financial or {}).get('confianza', 0.0)) or 0.0)
        _str = max(0.0, min(1.0, _str))
        if _sig in ('buy', 'sell') and _dt_s > 0.0:
            _corriente_A = -abs(self.bateria_vrfb.corriente_max_A) * 0.1 * _str
        else:
            _corriente_A = 0.0
        self.bateria_vrfb.inyectar_electrolitos(
            dopamina=estado_hormonal.get('dopamina_D', 0.5),
            cortisol=estado_hormonal.get('cortisol_C', 0.3),
            serotonina=estado_hormonal.get('serotonina_S', 0.5),
            volatilidad=volatility,
            gap=gap,
            potasio_out=estado_hormonal.get('potasio_out'),
            sodio_out=estado_hormonal.get('sodio_out'),
            potasio_in=estado_hormonal.get('potasio_in'),
            sodio_in=estado_hormonal.get('sodio_in'),
            corriente_A=_corriente_A,
            dt_s=_dt_s,
        )
        estado_bateria = self.bateria_vrfb.estado_bateria(reserva_externa=operational_reserve_ok())
        # FASE 6: exponer variables de tiempo para time_triad
        try:
            estado_bateria["market_phase"] = (financial or {}).get("regime", "INDEFINIDO")
            _score_an = float((financial or {}).get("anarmonico_score", 0.0) or 0.0)
            estado_bateria["geometry"] = "ELIPTICO" if _score_an > 0.6 else "HIPERBOLICO"
            estado_bateria["senal_lateral"] = (financial or {}).get("combined_signal", "hold")
            _fe_now = float(fe or 0.0)
            _fe_prev = float(getattr(entrada, "free_energy_prev", 0.0) or 0.0)
            estado_bateria["free_energy"] = _fe_now
            estado_bateria["free_energy_prev"] = _fe_prev
            estado_bateria["error_prediccion"] = round(_fe_now - _fe_prev, 6)
        except Exception:
            pass
        try:
            from OPTIMIZE.vrfb_semantic import build_semantic_state_v2 as _build_vrfb_sem_v2
            vrfb_semantic = _build_vrfb_sem_v2(estado_bateria, hormonas=estado_hormonal)
        except Exception:
            try:
                from OPTIMIZE.vrfb_semantic import build_semantic_state as _build_vrfb_sem
                vrfb_semantic = _build_vrfb_sem(estado_bateria)
            except Exception:
                vrfb_semantic = None
        vrfb_guard = vrfb_brake_guard(vrfb_semantic)
        if vrfb_guard["blocked"]:
            financial["risk_flags"] = list(financial.get("risk_flags", []))
            for _flag in ["vrfb_brake_guard_blocked", *vrfb_guard["reasons"]]:
                if _flag not in financial["risk_flags"]:
                    financial["risk_flags"].append(_flag)
            financial["signal"] = "hold"
            financial["combined_signal"] = "lateral"
            financial["regime"] = "VRFB_BRAKE_HOLD"
            financial["signal_strength"] = 0.0
            financial["decision_reason"] = (
                "Bloqueo por freno VRFB: " + ", ".join(vrfb_guard["reasons"]) + "."
            )
        
        # SI EL CORAZÓN DICE QUE NO HAY ENERGÍA, FORZAMOS HOLD
        if not estado_bateria.get("energia_ok", False):
            financial["risk_flags"] = list(financial.get("risk_flags", []))
            if "vrfb_energy_gate_blocked" not in financial["risk_flags"]:
                financial["risk_flags"].append("vrfb_energy_gate_blocked")
            financial["signal"] = "hold"
            financial["combined_signal"] = "lateral"
            financial["regime"] = "VRFB_ENERGY_HOLD"
            financial["signal_strength"] = 0.0
            financial["decision_reason"] = (
                "Bloqueo por agotamiento energético o voltaje insuficiente en la batería VRFB."
            )

        
        neural_block = False

        # Calculamos la Tríada Temporal
        triada = calcular_triada_temporal(estado_hormonal, error_prediccion=fe)
        
        # Calculamos el Flujo Neural (Sinapsis)
        neuro_flujo = flujo_neto(
            glutamato=estado_hormonal.get('glutamato_E', 0.6),
            noradrenalina=estado_hormonal.get('noradrenalina_N', 0.5),
            dopamina=estado_hormonal.get('dopamina_D', 0.5),
            gaba=estado_hormonal.get('gaba_G', 0.4),
            cortisol=estado_hormonal.get('cortisol_C', 0.3),
            serotonina=estado_hormonal.get('serotonina_S', 0.5)
        )
        
        # Guardamos esto en el paquete de cognición para la trazabilidad
        # (Se inyectará más abajo en package["cognicion"])
        
        # FILTRO DE SEGURIDAD NEURAL:
        # Si el flujo es INHIBIDO o el futuro está DESMOTIVADO, forzamos HOLD.
        # --- GOBERNANZA NEURAL ---
        # Según la imagen "Neurobiología del Tiempo", el HOLD es obligatorio si falla el futuro o el flujo.
        if neuro_flujo["estado"] == "INHIBIDO" or triada["futuro_prediccion"]["estado"] == "DESMOTIVADO":
            financial["risk_flags"] = list(financial.get("risk_flags", []))
            if "neural_flow_inhibited" not in financial["risk_flags"]:
                financial["risk_flags"].append("neural_flow_inhibited")
            financial["signal"] = "hold"
            financial["combined_signal"] = "lateral"
            financial["regime"] = "NEURAL_INHIBITION_HOLD"
            financial["signal_strength"] = 0.0
            financial["decision_reason"] = (
                "Bloqueo por homeostasis química: flujo neural inhibido o futuro desmotivado."
            )
            neural_block = True

        # Hamiltonian protection is a review/hold gate, not an order to flatten:
        # position and portfolio context are not available to this analysis-only motor.
        if abs(hamiltonian) > HAMILTONIAN_PROTECTION_LIMIT:
            financial["risk_flags"] = list(financial["risk_flags"])
            if "hamiltonian_protection_triggered" not in financial["risk_flags"]:
                financial["risk_flags"].append("hamiltonian_protection_triggered")
            financial["signal"] = "hold"
            financial["combined_signal"] = "lateral"
            financial["regime"] = "RISK_PROTECTION_HOLD"
            financial["signal_strength"] = 0.0
            financial["decision_reason"] = (
                "Se bloqueó la etiqueta direccional por el umbral de protección "
                "hamiltoniana; se requiere revisión manual."
            )

        decision = str(financial["signal"])
        signal_strength = float(financial["signal_strength"])

        # SCX cognitive diagnostics use only explicit direction/confidence fields.
        # signal_strength is a heuristic, not a calibrated probability.
        gyro_direction = giro.get("orientacion")
        signals = [{
            "name": "financial_engine",
            "direction": decision,
            "confidence": signal_strength,
            "confidence_kind": "heuristic_signal_strength",
        }]
        if gyro_direction in {"ALCISTA", "BAJISTA", "NEUTRO"} and isinstance(giro.get("confianza"), (int, float)):
            signals.append({
                "name": "gyroscope",
                "direction": gyro_direction,
                "confidence": float(giro["confianza"]),
                "confidence_kind": "module_heuristic_confidence",
            })
        cognitive = build_cognitive_report(
            decision=decision,
            signals=signals,
            regime_history=[*self._regime_history, str(financial["regime"])][-100:],
            decision_history=[*self._decision_history, decision][-50:],
            input_evidence={
                "cycle_id": cycle_id,
                "price_count": len(prices),
                "latest_price": current,
                "financial_signal": decision,
                "signal_strength_is_probability": False,
                "gyroscope_orientation": gyro_direction,
                "gyroscope_confidence": giro.get("confianza"),
            },
        )
        cognitive["triada_temporal"] = triada
        cognitive["flujo_neural"] = neuro_flujo
        cognitive["carga_mental"] = cognitive_load
        cognitive["free_energy"] = fe
        # DSX owns enforcement; SCX only reports coherence and counterevidence.
        dsx_gate = cognitive_execution_guard(
            cognitive["coherencia"], cognitive["contraevidencia"],
            dissonance_threshold=0.40, counterevidence_threshold=0.35,
            panic=defense._panic_path().exists(),
        )
        cognitive["operational_policy"]["dsx_guard"] = dsx_gate
        cognitive["operational_policy"]["hard_block"] = dsx_gate["blocked"]
        if neural_block:
            cognitive["operational_policy"]["hard_block"] = True
            cognitive["operational_policy"]["status"] = "neural_inhibition"
        # A measured contradiction is a hold/review gate, never an order.
        if dsx_gate["blocked"]:
            decision = "hold"
            signal_strength = 0.0
            financial["signal"] = "hold"
            financial["combined_signal"] = "lateral"
            financial["risk_flags"] = list(financial.get("risk_flags", []))
            if "cognitive_contradiction_review" not in financial["risk_flags"]:
                financial["risk_flags"].append("cognitive_contradiction_review")
            financial["decision_reason"] = (
                "La capa cognitiva detectó disonancia/contraevidencia sobre el umbral; "
                "el ciclo queda en HOLD para revisión."
            )
            cognitive["decision"] = decision
            cognitive["operational_policy"]["hard_block"] = True
            cognitive["operational_policy"]["status"] = "hold_for_review"

        # --- BDNF plasticidad bloqueada (veto, spec v3.0) ---
        if getattr(entrada, "plasticidad_bloqueada", False):
            decision = "hold"
            signal_strength = 0.0
            financial["signal"] = "hold"
            financial["combined_signal"] = "lateral"
            financial["regime"] = "BDNF_PLASTICIDAD_HOLD"
            financial["signal_strength"] = 0.0
            rf = list(financial.get("risk_flags", []))
            if "bdnf_plasticidad_bloqueada" not in rf:
                rf.append("bdnf_plasticidad_bloqueada")
            financial["risk_flags"] = rf
            financial["decision_reason"] = (
                "Veto BDNF: plasticidad bajo umbral; no asimilar patrones corruptos."
            )
            cognitive["decision"] = decision
            cognitive["operational_policy"]["hard_block"] = True
            cognitive["operational_policy"]["status"] = "bdnf_plasticidad_bloqueada"

        # Actual cycle integration: SCX report + explicit FEX evidence -> final DSX gate -> AEX review-only stub.
        # Missing provider/report is deliberately fail-closed; no governance metrics are fabricated here.
        panic_active = defense._panic_path().exists()
        try:
            fex_report = self.fex_report_provider(financial, cognitive, current) if self.fex_report_provider else None
        except Exception as error:
            fex_report = None
            cognitive["operational_policy"]["fex_provider_error"] = type(error).__name__
        intent_context = {
            "accion": str(decision),
            "tamano": 0.0,
            "confianza": float(signal_strength),
            "razon": str(financial.get("decision_reason", "")),
        }
        dsx_final = final_execution_guard(
            cognitive["coherencia"], cognitive["contraevidencia"], fex_report,
            panic=panic_active, decision_context=intent_context, reference_price=current,
        )
        dsx_signature_valid = verificar_autorizacion_ejecucion(
            dsx_final, intent_context, current,
        )
        # Review-only handoff is always HOLD with zero size; preserve the analytical
        # signal separately so it cannot be mistaken for an actionable order.
        # ─── INTEGRACIÓN DEL OPERADOR BIOLÓGICO (AEX) ───
        from AEX.DECISION.operador import ensamblar_operacion, score_con_signo
        from OPTIMIZE.kelly_vince import kelly_clasico

        cortisol_ok = float(estado_hormonal.get("cortisol_C", 0.3)) <= 0.5
        from math import isfinite as _finito_num

        def _unidad(x, si_invalido):
            x = float(x)
            return max(0.0, min(1.0, x)) if _finito_num(x) else si_invalido

        agresividad = _unidad(neuro_flujo.get("flujo_neto", 0.0), 0.0)

        confianza = float(signal_strength)
        size_kelly = 0.0 if decision == "hold" or financial["risk_flags"] else kelly_clasico(max(0.1, confianza), 2.0, 1.0)
        size_kelly_adapted = size_kelly * (1.0 - _unidad(cognitive_load, 1.0))
        size_mcx = agresividad
        size_dsx = 1.0 if cortisol_ok else 0.0
        size_fe = _unidad(1.0 - fe, 0.0)
        size_expo = 0.1

        aex_score = score_con_signo(decision, signal_strength)
        aex_intent = ensamblar_operacion(
            score_direccional=float(aex_score),
            confianza=confianza,
            fase=str(financial.get("regime", "LATERAL")),
            size_kelly=size_kelly,
            size_kelly_adapted=size_kelly_adapted,
            size_mcx=size_mcx,
            size_dsx=size_dsx,
            size_fe=size_fe,
            size_expo=size_expo,
            hurst=h_val if len(prices) >= 20 else None,
            volatilidad=volatility if len(prices) > 20 else None,
            precio=current,
        )
        aex_intent["status"] = "BLOCKED_REVIEW_ONLY"
        original_decision = aex_intent.get("decision", "HOLD")
        block_reasons = []
        if original_decision == "HOLD":
            block_reasons.append("hold_signal")
        if panic_active:
            block_reasons.append("panic_active")
        if dsx_final["blocked"]:
            block_reasons.append("dsx_final_gate_blocked")
        if not dsx_signature_valid:
            block_reasons.append("dsx_authorization_invalid_or_expired")
        if not block_reasons:
            block_reasons.append("review_required_before_execution")
        aex_intent["block_reasons"] = block_reasons
        if aex_intent.get("review_required") or not aex_intent.get("ejecucion_autorizada", False):
            if "explicit_authorization_missing" not in aex_intent["block_reasons"]:
                aex_intent["block_reasons"].append("explicit_authorization_missing")
        if panic_active or dsx_final["blocked"] or not dsx_signature_valid:
            aex_intent["decision"] = "HOLD"
            aex_intent["decision_canonical"] = "hold"
            aex_intent["size_final"] = 0.0
            aex_intent["review_required"] = False
            aex_intent["requiere_autorizacion_explicita"] = False
        # ─── FIN DEL PARCHE ───
        if decision == "hold" or financial["risk_flags"]:
            aex_intent["decision"] = "HOLD"
            aex_intent["decision_canonical"] = "hold"
            aex_intent["size_final"] = 0.0
            aex_intent["review_required"] = False
            aex_intent["requiere_autorizacion_explicita"] = False
            if "analytical_hold_or_risk_flags" not in aex_intent["block_reasons"]:
                aex_intent["block_reasons"].append("analytical_hold_or_risk_flags")
        aex_intent["requested_signal"] = decision
        # AEX only receives a review intent. This path never calls generar_orden/execute_order.
        cognitive["operational_policy"]["fex_report_status"] = (
            "provided" if isinstance(fex_report, dict) else "missing_fail_closed"
        )
        cognitive["operational_policy"]["dsx_final_gate"] = dsx_final
        cognitive["operational_policy"]["dsx_signature_valid"] = dsx_signature_valid
        cognitive["operational_policy"]["aex_review_intent"] = aex_intent
        cognitive["operational_policy"]["execution_handoff"] = {
            "cycle_id": cycle_id,
            "status": "BLOCKED" if dsx_final["blocked"] or not dsx_signature_valid else "REVIEW_REQUIRED",
            "trading_enabled": False,
            "orders_created": False,
            "orders_executed": False,
        }

        # Record the final observed cycle decision in bounded, process-local memory.
        self._regime_history.append(str(financial["regime"]))
        self._decision_history.append(decision)
        self._regime_history = self._regime_history[-100:]
        self._decision_history = self._decision_history[-50:]
        cognitive["memoria"] = resumir_memoria_decisiones(self._decision_history)
        cognitive["contexto"] = {
            **cognitive["contexto"],
            "historial_fases": list(self._regime_history),
            "memoria_status": "process_local_not_persistent",
        }

        decisiones_permitidas = (
            not panic_active
            and not dsx_final["blocked"]
            and bool(dsx_signature_valid)
            and not vrfb_guard["blocked"]
        )
        decisions: list[dict[str, Any]] = []
        if decision == "buy" and not financial["risk_flags"] and decisiones_permitidas:
            decisions = [{
                "accion": "COMPRAR",
                "confianza": signal_strength,
                "modo": "ANALISIS_FINANCIERO",
            }]
        elif decision == "sell" and not financial["risk_flags"] and decisiones_permitidas:
            decisions = [{
                "accion": "VENDER",
                "confianza": signal_strength,
                "modo": "ANALISIS_FINANCIERO",
            }]

        cognitive["triada_temporal"] = triada
        cognitive["flujo_neural"] = neuro_flujo
        
        cognitive["estado_bateria_vrfb"] = estado_bateria
        cognitive["vrfb_semantic"] = vrfb_semantic
        cognitive["operational_policy"]["vrfb_brake_guard"] = vrfb_guard
        cognitive["operational_policy"]["vrfb_tank_telemetry_present"] = bool(
            estado_bateria.get("tanques")
        )
        cognitive["sensores_biologicos"] = {
            "trpv1_dolor": float(entrada.trpv1_dolor),
            "bdnf_plasticidad": float(entrada.bdnf_plasticidad),
            "plasticidad_bloqueada": bool(entrada.plasticidad_bloqueada),
            "radar_alerta": entrada.radar_alerta,
            "authority": "diagnostic_evidence_not_gate",
        }
        package: dict[str, Any] = {
            "cycle_id": cycle_id,
            "timestamp": int(time.time()),
            "economic_feedback": _build_economic_feedback(fex_report),
            "contexto": {
                "cycle_id": cycle_id,
                "market_phase": financial["regime"],
                "geometry_regime": "ELIPTICO" if score_anarmonico > 0.6 else "HIPERBOLICO",
                "señal_combinada": financial["combined_signal"],
                "last_decision": decision,
                "decision_financiera": decision,
                "decision_subsistema_original": legacy_decision,
                "confianza_subsistema_original": legacy_confidence,
                "decision_subsistema_original_rol": "diagnostico_no_autoritativo",
                "decision_subsistema_original_es_estocastico": False,
                "signal_strength": signal_strength,
                "signal_strength_is_probability": False,
                "financial_risk_flags": financial["risk_flags"],
                "carga_mental": cognitive_load,
                "hamiltoniano": hamiltonian,
                "modo": "PROTECCION" if financial["risk_flags"] else "ANALISIS_FINANCIERO",
                "trading_enabled": False,
                "orders_created": False,
                "orders_executed": False,
                "dynamic_constraints": constraints_report,
                "growth_allowed": constraints_report["growth_allowed"],
            },
            "percepcion_espacial": {
                "hurst": round(h_val, 4),
                "gap_detectado": round(gap, 6),
                "inercia": round(inertia, 6),
                "free_energy": round(fe, 4),
                "vrfb_potencial": estado_bateria.get("potencial_celda"),
                "trpv1_dolor": float(entrada.trpv1_dolor),
                "bdnf_plasticidad": float(entrada.bdnf_plasticidad),
                "plasticidad_bloqueada": bool(entrada.plasticidad_bloqueada),
                "radar_alerta": entrada.radar_alerta,
                "active_inference_surprise": round(sorpresa_cuantica, 4),
                "active_inference_free_energy": round(fe_cuantica, 4),
                "analisis_financiero": financial,
                "dynamic_constraints": constraints_report,
                "growth_allowed": constraints_report["growth_allowed"],
                "decision_subsistema_original": legacy_decision,
                "decision_subsistema_original_rol": "diagnostico_no_autoritativo",
                "decision_subsistema_original_es_estocastico": False,
            },
            "giroscopio": giro,
            "razon_anarmonica": {
                "cross_ratio": round(cr_val, 6),
                "score": round(score_anarmonico, 4),
                "senal": legacy_decision,
                "zona": "estable" if score_anarmonico > 0.7 else "indefinido",
            },
            "cognicion": cognitive,
        }
        self.transductor.volcar_estado_quimico(package)
        # --- Secreción hormonal + snapshot (El Sagrario) ---
        try:
            from REASON.flujo_neural import evaluar_flujo as _ef
            from OPTIMIZE.state_paths import snapshot_hormonas as _snap
            _dictamen = _ef()
            _fe_prev_snap = float(getattr(entrada, "free_energy_prev", 0.0) or 0.0)
            _snap(
                self.transductor.leer_estado_actual().get("concentracion_actual", {}),
                tag=str(cycle_id)[:12],
                extra={
                    "ejecucion_permitida": _dictamen.get("ejecucion_permitida", False),
                    "razon_bloqueo": _dictamen.get("razon_bloqueo"),
                    "guards": _dictamen.get("guards", {}),
                    "free_energy": float(fe or 0.0),
                    "error_prediccion": round(float(fe or 0.0) - _fe_prev_snap, 6),
                },
            )
        except Exception as exc:
            cognitive["operational_policy"]["snapshot_error"] = type(exc).__name__
        state = CathedralState(
            int(time.time()),
            decision,
            signal_strength,
            round(fe, 4),
            self.transductor.leer_estado_actual().get("concentracion_actual", {}),
            giro,
            package["razon_anarmonica"],
            package["percepcion_espacial"],
            hamiltonian,
            cognitive_load,
        )
        state.decisiones = decisions
        state.cognicion = cognitive
        state.regimen = str(financial["regime"])
        state.señal_combinada = str(financial["combined_signal"])
        state.percepcion_espacial["cycle_id"] = cycle_id
        return state

    def bucle_infinito(self) -> None:
        """Continuously analyze validated input without modifying its snapshot."""
        print("CatedralX Motor Financiero v1 - análisis sin ejecución de órdenes")
        while True:
            try:
                datos = self._leer_snapshot_percibido()
                if not datos:
                    time.sleep(2)
                    continue

                freshness = validate_snapshot_payload(datos)
                if not freshness["healthy"]:
                    print(
                        "Ciclo omitido: snapshot rechazado "
                        f"({freshness['reason']})"
                    )
                    time.sleep(2)
                    continue

                entrada = self._construir_sensory_input(datos, freshness=freshness)
                estado = execute_cycle(entrada)
                hurst = estado.percepcion_espacial.get("hurst", 0.5)
                print(
                    f"Ciclo completado | Decision: {estado.decision} "
                    f"| Hurst: {hurst:.4f}"
                )
                time.sleep(3)
            except Exception as error:
                print(f"Error en ciclo: {error}")
                time.sleep(2)


def execute_cycle(
    sensory_data: SensoryInput,
    cycle_id: str | None = None,
    *,
    trace_id: str | None = None,
) -> CathedralState:
    """Run one analysis with shared cycle and W3C trace identifiers."""
    identifier = cycle_id or str(uuid.uuid4())
    trace_identifier = uuid.uuid4().hex if trace_id is None else trace_id
    if (
        not isinstance(trace_identifier, str)
        or len(trace_identifier) != 32
        or any(char not in "0123456789abcdef" for char in trace_identifier)
        or trace_identifier == "0" * 32
    ):
        raise ValueError("trace_id debe ser un W3C trace ID hexadecimal de 32 caracteres")
    # DSX resource gate: a cycle cannot start without operational budget.
    # Credits are virtual compute quotas, not physical/electrical energy.
    energy_receipt, energy_snapshot, energy_ledger_record = consume_cycle_budget(identifier)
    state = think(
        sensory_data, sensory_data.precio_historico, identifier,
        trace_id=trace_identifier,
    )
    state.percepcion_espacial["trace_id"] = trace_identifier

    # MSX cycle evidence: persistable provenance records are attached to the
    # same DecisionResult consumed by the append-only result store.
    from MSX.provenance import aggregate_cycle, build_provenance

    energy_record = build_provenance(
        "resource_budget_authorization",
        "DSX",
        "1",
        {
            "cycle_id": identifier,
            "trace_id": trace_identifier,
            "transaction_id": energy_receipt.transaction_id,
            "reservoir": energy_receipt.reservoir,
            "credits_spent": energy_receipt.amount,
            "ledger_sequence": energy_ledger_record["sequence"],
            "ledger_record_hash": energy_ledger_record["record_hash"],
        },
        output={
            "authorized": True,
            "operational_balance": energy_receipt.balance,
            "state_of_charge": energy_snapshot["state_of_charge"],
            "adaptive_balance": energy_snapshot["adaptive"].charge,
        },
        vector="DSX",
        status="authorized",
    )
    sensory_record = build_provenance(
        "sensory_observation",
        "PERCEIVE",
        "1",
        {
            "cycle_id": identifier,
            "trace_id": trace_identifier,
            "price_count": len(sensory_data.precio_historico),
            "current_price": float(sensory_data.precio_actual),
            "gap": float(sensory_data.gap),
            "inertia": float(sensory_data.inercia),
        },
        output={"accepted_for_reasoning": True},
        vector="RSX",
        status="observed",
    )
    reasoning_record = build_provenance(
        "reasoning_result",
        "REASON",
        "1",
        {
            "cycle_id": identifier,
            "trace_id": trace_identifier,
            "sensory_record_id": sensory_record["id"],
        },
        output={
            "decision": state.decision,
            "free_energy": float(state.free_energy),
            "hamiltonian": float(state.hamiltoniano),
            "signal_strength": float(state.confianza),
            "regime": str(state.regimen),
        },
        vector="SCX",
        parent=sensory_record["id"],
        status="computed",
    )
    cognitive = state.cognicion if isinstance(state.cognicion, dict) else {}
    policy = cognitive.get("operational_policy", {})
    if not isinstance(policy, dict):
        policy = {}
    dsx_record = build_provenance(
        "safety_regulation",
        "DSX",
        "1",
        {
            "cycle_id": identifier,
            "trace_id": trace_identifier,
            "reasoning_record_id": reasoning_record["id"],
        },
        output={
            "hard_block": bool(policy.get("hard_block", True)),
            "execution_handoff": policy.get("execution_handoff", {
                "status": "UNVERIFIED",
                "trading_enabled": False,
                "orders_created": False,
                "orders_executed": False,
            }),
        },
        vector="DSX",
        parent=reasoning_record["id"],
        status="regulated",
    )
    records = [energy_record, sensory_record, reasoning_record, dsx_record]
    cognitive["resource_budget"] = {
        "status": "authorized",
        "transaction_id": energy_receipt.transaction_id,
        "credits_spent": energy_receipt.amount,
        "operational_balance": energy_receipt.balance,
        "adaptive_balance": energy_snapshot["adaptive"].charge,
        "state_of_charge": energy_snapshot["state_of_charge"],
        "unit": "virtual_compute_credit",
        "durability": "msx_hash_chained_jsonl",
        "ledger_sequence": energy_ledger_record["sequence"],
        "ledger_record_hash": energy_ledger_record["record_hash"],
    }
    cognitive["provenance"] = records
    cognitive["cycle_trace"] = aggregate_cycle(identifier, records)
    state.cognicion = cognitive
    return state

class _LazyOrchestrator:
    """Defer shared state loading until a caller actually runs an orchestration cycle."""

    def __init__(self) -> None:
        object.__setattr__(self, "_instance", None)

    def _get_instance(self) -> Orchestrator:
        instance = object.__getattribute__(self, "_instance")
        if instance is None:
            instance = Orchestrator()
            object.__setattr__(self, "_instance", instance)
        return instance

    def __getattr__(self, name: str) -> Any:
        return getattr(self._get_instance(), name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "_instance":
            object.__setattr__(self, name, value)
        else:
            setattr(self._get_instance(), name, value)


_think_orchestrator = _LazyOrchestrator()


def think(
    sensory_input: SensoryInput,
    historial_precios: list[float],
    ciclo_id: str,
    *,
    trace_id: str | None = None,
) -> CathedralState:
    """Run deterministic financial analysis plus optional geometry diagnostics."""
    raw_prices = list(historial_precios)
    current = float(sensory_input.precio_actual)
    if not math.isfinite(current) or current <= 0:
        raise ValueError("precio_actual debe ser positivo y finito.")
    if raw_prices and raw_prices[-1] != current:
        raw_prices.append(current)
    gap_value = float(sensory_input.gap)
    inertia_value = float(sensory_input.inercia)
    if (
        not math.isfinite(gap_value)
        or not math.isfinite(inertia_value)
        or not -1.0 <= gap_value <= 1.0
        or not -1.0 <= inertia_value <= 1.0
    ):
        raise ValueError("gap e inercia deben ser finitos y estar en [-1, 1].")

    entrada = SensoryInput(
        precio_historico=raw_prices,
        precio_actual=current,
        gap=gap_value,
        inercia=inertia_value,
        trpv1_dolor=float(getattr(sensory_input, "trpv1_dolor", 0.0)),
        bdnf_plasticidad=float(getattr(sensory_input, "bdnf_plasticidad", 1.0)),
        plasticidad_bloqueada=bool(getattr(sensory_input, "plasticidad_bloqueada", False)),
        radar_alerta=getattr(sensory_input, "radar_alerta", None),
        free_energy_prev=sensory_input.free_energy_prev,
        dynamic_constraints=dict(sensory_input.dynamic_constraints),
        central_dimensions_bp=dict(sensory_input.central_dimensions_bp),
    )
    # ejecutar_ciclo validates financial inputs before touching persistent state.
    state = _think_orchestrator.ejecutar_ciclo(entrada, cycle_id=ciclo_id)
    # Financial validation has passed in ejecutar_ciclo; normalize only for diagnostics.
    prices = [float(value) for value in raw_prices]
    try:
        geo_state = geometry.analyze_geometry(prices)
    except Exception as exc:
        # The financial output remains usable if this exploratory diagnostic fails.
        geo_state = {
            "regimen": "INDEFINIDO",
            "señal_combinada": "lateral",
            "diagnostic_error": type(exc).__name__,
        }
    neurovector = construir_neurovector(
        state.giroscopio,
        geo_state,
        state.percepcion_espacial.get("hurst", 0.5),
        state.free_energy,
    )
    state.neurovector = neurovector
    state.percepcion_espacial["diagnostico_geometrico"] = {
        key: value for key, value in geo_state.items() if key != "diagnostic_error"
    }
    if "diagnostic_error" in geo_state:
        state.percepcion_espacial["diagnostico_geometrico_error"] = geo_state["diagnostic_error"]
    state.percepcion_espacial["ciclo_id"] = ciclo_id
    state.percepcion_espacial["cycle_id"] = ciclo_id
    if trace_id is not None:
        state.percepcion_espacial["trace_id"] = trace_id
    state.percepcion_espacial["neurovector"] = neurovector
    # Preserve upstream governance inputs without deriving or recalibrating them.
    state.percepcion_espacial["central_dimensions_bp"] = dict(
        sensory_input.central_dimensions_bp
    )
    state.percepcion_espacial["dynamic_constraints_input"] = dict(
        sensory_input.dynamic_constraints
    )

    # --- REGLA CENTRAL (Catedral) ---
    try:
        from REASON.multicriteria import CathedralEvaluation

        # Every scored dimension must be supplied explicitly in integer basis points.
        # A market direction is not a measurement of economic viability.
        central_dimensions = state.percepcion_espacial.get("central_dimensions_bp", {})
        if not isinstance(central_dimensions, dict):
            central_dimensions = {}

        # Missing governance is a block, not permission. The central rule consumes
        # the dynamic-governance report; it does not infer calibration from defaults.
        constraints = state.percepcion_espacial.get("dynamic_constraints", {})
        dynamic_inputs = state.percepcion_espacial.get("dynamic_constraints_input", {})
        if not isinstance(dynamic_inputs, dict):
            dynamic_inputs = {}
        if not isinstance(constraints, dict) or constraints.get("growth_allowed") is not True:
            raw_reasons = constraints.get("issues", []) if isinstance(constraints, dict) else []
            blocking_reasons = [str(reason) for reason in raw_reasons if str(reason)]
            if not blocking_reasons:
                blocking_reasons = ["DYNAMIC_GOVERNANCE_NOT_VERIFIED"]
        else:
            blocking_reasons = []

        engine = CathedralEvaluation(
            viability=central_dimensions.get("viability_bp"),
            human_value=central_dimensions.get("human_value_bp"),
            distribution=central_dimensions.get("distribution_bp"),
            reinvestment=dynamic_inputs.get("reinvestment_surplus"),
            resilience=central_dimensions.get("resilience_bp"),
            evidence=central_dimensions.get("evidence_bp"),
        )
        verdict = engine.evaluate(blocking_reasons=blocking_reasons)
        state.cognicion["cathedral_verdict"] = verdict
    except Exception as e:
        # Fail-safe: evaluation errors are blocked and hashed, never accepted.
        try:
            from REASON.multicriteria import blocked_uncertainty

            state.cognicion["cathedral_verdict"] = blocked_uncertainty(
                reason="EVALUATION_ERROR",
                next_action="REVISAR_LOGS",
                blocking_reasons=[type(e).__name__],
            )
        except Exception:
            # If the central rule itself cannot be imported, preserve an explicit
            # blocked state. The result contract will reject it without a hash.
            state.cognicion["cathedral_verdict"] = {
                "status": "BLOCKED_UNCERTAINTY",
                "reason": "CENTRAL_RULE_UNAVAILABLE",
                "next_action": "REVISAR_LOGS",
            }

    return state

if __name__ == "__main__":
    _think_orchestrator.bucle_infinito()
