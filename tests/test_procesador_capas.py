"""Regression tests for the layered state grafted into ProcesadorEndocrino."""

from OPTIMIZE.procesador import ProcesadorEndocrino

def _package(cycle_id: str, timestamp: int) -> dict:
    return {
        "cycle_id": cycle_id,
        "timestamp": timestamp,
        "economic_feedback": {"status": "evaluated", "money_moved": False},
        "contexto": {
            "market_phase": "tendencia_alcista",
            "señal_combinada": "buy",
            "signal_strength": 0.72,
            "last_decision": "buy",
            "carga_mental": 0.31,
            "financial_risk_flags": [],
            "dynamic_constraints": {"state": "normal"},
            "growth_allowed": True,
        },
        "percepcion_espacial": {"dynamic_constraints": {"state": "normal"}},
        "giroscopio": {"confianza": 0.81},
        "razon_anarmonica": {"estado": "estable"},
        "cognicion": {
            "coherencia": {
                "coherencia": 0.8,
                "disonancia": 0.2,
                "consenso_cualitativo": "alto",
            },
            "contraevidencia": {"fuerza_contra": 0.1, "senales_opuestas": []},
            "metacognicion": {"riesgo_caos": 0.15},
            "triada_temporal": {
                "futuro_prediccion": {"motivacion": 0.6, "estado": "expansion"}
            },
            "operational_policy": {"status": "normal", "hard_block": False},
            "sensores_biologicos": {"cortisol": "ok"},
        },
    }

def test_capas_persisten_firmadas_y_se_recargan(tmp_path) -> None:
    target = tmp_path / "hormonas.json"
    proc = ProcesadorEndocrino(output_path=target)

    proc.volcar_estado_quimico(_package("capas-1", 1_700_000_000))
    estado = proc.leer_estado_actual()

    required = {
        "cycle_id", "timestamp_ciclo", "derivadas_estado_dt",
        "macro_estados_sinteticos", "dinamica_temporal", "contexto_reciente",
        "percepcion_espacial", "giroscopio", "razon_anarmonica", "cognicion",
        "coherencia_cognitiva", "prediccion_inmediata", "calidad_sensorial",
        "estado_metacognitivo", "economic_feedback",
    }
    assert required <= estado.keys()
    assert estado["economic_feedback"] == {"status": "evaluated", "money_moved": False}
    assert set(estado["derivadas_estado_dt"]) == {
        "dO_dt", "dD_dt", "dS_dt", "dC_dt", "dA_dt", "dM_dt",
    }
    assert estado["dinamica_temporal"]["unidad_derivadas"] == "delta_por_ciclo"
    assert estado["dinamica_temporal"]["persistencia_regimen"] == 1
    assert estado["macro_estados_sinteticos"]["modelo"] == "heuristico_sintetico_no_calibrado"
    assert estado["macro_estados_sinteticos"]["fase_oscilacion"] == "no_evaluable_sin_hora_local"
    assert estado["coherencia_cognitiva"]["disonancia"] == 0.2
    assert estado["prediccion_inmediata"]["confianza_es_probabilidad"] is False
    assert estado["calidad_sensorial"]["latencia_api_ms"] is None
    assert estado["estado_metacognitivo"]["carga_mental"] == 0.31

    proc.volcar_estado_quimico(_package("capas-2", 1_700_000_060))
    estado2 = proc.leer_estado_actual()
    assert estado2["dinamica_temporal"]["persistencia_regimen"] == 2
    assert estado2["dinamica_temporal"]["tiempo_en_fase_segundos"] == 60

    reloaded = ProcesadorEndocrino(output_path=target)
    assert reloaded.capas["cycle_id"] == "capas-2"
    assert reloaded.capas["cognicion"]["coherencia"]["disonancia"] == 0.2
    assert reloaded.dinamica_temporal["persistencia_regimen"] == 2

    reloaded.volcar_estado_quimico(_package("capas-3", 1_700_000_120))
    estado3 = reloaded.leer_estado_actual()
    assert estado3["dinamica_temporal"]["persistencia_regimen"] == 3
    assert estado3["dinamica_temporal"]["tiempo_en_fase_segundos"] == 120
