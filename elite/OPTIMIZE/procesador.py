"""Endocrine homeostasis processor for the reasoning layer."""
import fcntl
import hashlib
import hmac
import json
import logging
import math
import os
import tempfile
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from .state_paths import canonical_state_path

logger = logging.getLogger(__name__)

# H-03: integrity of the hormonal state. HMAC-SHA256 over the canonical
# state body, same keyring pattern as DSX guards / snapshot signing
# (versioned keyring, legacy secret fallback, keys >= 32 bytes).
# The key is intentionally separate from the snapshot and DSX keys:
# different trust domains must not share signing keys.
HORMONAS_HMAC_SECRET_ENV = "CATEDRALX_HORMONAS_HMAC_KEY"
HORMONAS_KEYRING_ENV = "CATEDRALX_HORMONAS_KEYRING"
HORMONAS_ACTIVE_KEY_ID_ENV = "CATEDRALX_HORMONAS_ACTIVE_KEY_ID"
_INTEGRITY_ALG = "HMAC-SHA256"
_MIN_KEY_BYTES = 32

PARAMS = {
    "prod_O": 0.05, "prod_D": 0.15, "prod_S": 0.08, "prod_C": 0.005,
    "prod_A": 0.03, "prod_M": 0.01, "decay_O": 0.15, "decay_D": 0.12,
    "decay_S": 0.10, "decay_C": 0.25, "decay_A": 0.20, "decay_M": 0.05,
    "alpha1": 0.3, "alpha2": 0.2, "gamma1": 0.4, "gamma2": 0.1,
    "beta1": 0.02, "beta2": 0.15, "lam": 0.1, "theta": 0.05,
}


def _s(value: Any) -> Any:
    if isinstance(value, (bool, np.bool_)):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    return value


def _hormonas_keyring() -> tuple[str, dict[str, bytes]]:
    """Load the hormonal-state signing keyring (None-safe: see _sign_state)."""
    raw_ring = os.environ.get(HORMONAS_KEYRING_ENV, "")
    active_id = os.environ.get(HORMONAS_ACTIVE_KEY_ID_ENV, "")
    if raw_ring:
        try:
            parsed = json.loads(raw_ring)
        except (TypeError, ValueError) as exc:
            raise PermissionError("Keyring de hormonas inválido; firma bloqueada") from exc
        if not isinstance(parsed, dict) or not active_id or active_id not in parsed:
            raise PermissionError("Keyring de hormonas sin clave activa válida; firma bloqueada")
        keys: dict[str, bytes] = {}
        for key_id, secret in parsed.items():
            if (
                not isinstance(key_id, str)
                or not key_id
                or not isinstance(secret, str)
                or len(secret.encode("utf-8")) < _MIN_KEY_BYTES
            ):
                raise PermissionError("Keyring de hormonas contiene clave inválida; firma bloqueada")
            keys[key_id] = secret.encode("utf-8")
        return active_id, keys
    legacy = os.environ.get(HORMONAS_HMAC_SECRET_ENV, "").encode("utf-8")
    if len(legacy) < _MIN_KEY_BYTES:
        raise PermissionError(
            "Firma de hormonas bloqueada: configure keyring versionado o "
            "CATEDRALX_HORMONAS_HMAC_KEY con al menos 32 bytes"
        )
    return "legacy", {"legacy": legacy}


def _sign_state(body: dict[str, Any]) -> dict[str, Any]:
    """Create an HMAC envelope; refuse persistence when no valid key exists."""

    active_key_id, keys = _hormonas_keyring()
    canonical = json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    signature = hmac.new(keys[active_key_id], canonical, hashlib.sha256).hexdigest()
    return {"key_id": active_key_id, "alg": _INTEGRITY_ALG, "signature": signature}


def _verify_state_integrity(data: dict[str, Any]) -> None:
    """Fail closed when a PRESENT integrity envelope does not verify.

    Legacy files without an envelope are accepted (migration path for state
    written before H-03); they are re-signed on the next save once a key
    is configured.
    """
    envelope = data.get("integrity")
    if envelope is None:
        raise ValueError(
            "hormonas.json: estado sin firma; ejecute migrar_estado_legacy() "
            "para crear una copia de respaldo y firmarlo explícitamente"
        )
    if not isinstance(envelope, dict) or envelope.get("alg") != _INTEGRITY_ALG:
        raise ValueError("hormonas.json: envelope de integridad inválido")
    key_id = envelope.get("key_id")
    signature = envelope.get("signature")
    if not isinstance(key_id, str) or not key_id or not isinstance(signature, str):
        raise ValueError("hormonas.json: envelope de integridad inválido")
    body = {key: value for key, value in data.items() if key != "integrity"}
    canonical = json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    try:
        _active, keys = _hormonas_keyring()
        key = keys[key_id]
    except (PermissionError, KeyError) as exc:
        raise ValueError(
            "hormonas.json: no se puede verificar la integridad (clave no disponible)"
        ) from exc
    expected = hmac.new(key, canonical, hashlib.sha256).hexdigest()
    try:
        match = hmac.compare_digest(signature, expected)
    except (TypeError, ValueError):
        match = False
    if not match:
        raise ValueError("hormonas.json: integridad inválida (contenido manipulado o corrupto)")



def _macro_estados(conc, disonancia=None):
    O, D, S, C, A = [float(conc.get(k, 0.0)) for k in ("oxitocina_O", "dopamina_D", "serotonina_S", "cortisol_C", "adrenalina_A")]
    clip = lambda v: round(max(0.0, min(1.0, v)), 4)
    return {
        "felicidad": clip(0.3 * O + 0.4 * D + 0.3 * S - 0.2 * C),
        "ansiedad": clip(0.4 * A + 0.5 * C - 0.1 * O - 0.2 * S),
        "motivacion": clip(0.6 * D + 0.2 * O - 0.2 * C),
        "estres_critico": bool(C > 0.7 or (isinstance(disonancia, (int, float)) and disonancia > 0.6)),
        "fase_oscilacion": "no_evaluable_sin_hora_local",
        "modelo": "heuristico_sintetico_no_calibrado",
    }

def _vistas_cognitivas(capas, contexto):
    d = lambda x: x if isinstance(x, dict) else {}
    cog = d(capas.get("cognicion", {}))
    coh, contra, meta = d(cog.get("coherencia", {})), d(cog.get("contraevidencia", {})), d(cog.get("metacognicion", {}))
    tri, pol = d(cog.get("triada_temporal", {})), d(cog.get("operational_policy", {}))
    fut, res = d(tri.get("futuro_prediccion", {})), d(contexto.get("dynamic_constraints", {}))
    opuestas = contra.get("senales_opuestas", [])
    return {
        "coherencia_cognitiva": {
            "alineacion_vectores": coh.get("coherencia"), "disonancia": coh.get("disonancia"),
            "consenso_interno": coh.get("consenso_cualitativo", "NO_EVALUABLE"),
            "conflictos": [x.get("name") for x in opuestas if isinstance(x, dict)],
            "fuerza_contra": contra.get("fuerza_contra"), "evidence_status": coh.get("evidence_status"),
        },
        "prediccion_inmediata": {
            "direccion_probable": contexto.get("señal_combinada"), "decision": contexto.get("last_decision"),
            "confianza": contexto.get("signal_strength"), "confianza_es_probabilidad": False,
            "motivacion": fut.get("motivacion"), "estado_futuro": fut.get("estado"),
            "horizonte_segundos": None, "prob_reversion": None, "riesgo_caos": meta.get("riesgo_caos"),
        },
        "calidad_sensorial": {
            "estado_restricciones": res.get("state"), "growth_allowed": contexto.get("growth_allowed"),
            "sensores_biologicos": cog.get("sensores_biologicos", {}),
            "latencia_api_ms": None, "fuentes_activas": None, "integridad_datos": None,
            "evidence_status": "sin_medicion_de_latencia_ni_fuentes",
        },
        "estado_metacognitivo": {
            **meta, "carga_mental": contexto.get("carga_mental"), "modo_operativo": pol.get("status"),
            "hard_block": pol.get("hard_block"), "autoconfianza": None,
            "fatiga_decisional": None, "capacidad_adaptativa": None,
        },
    }

class ProcesadorEndocrino:
    """Translate surprise and market dynamics into hormone concentrations."""

    def __init__(self, output_path: Path | None = None) -> None:
        self.output_path = (
            Path(output_path).expanduser().resolve()
            if output_path is not None
            else canonical_state_path()
        )
        self.conc: dict[str, float] = {
            "oxitocina_O": 0.45, "dopamina_D": 0.60, "serotonina_S": 0.50,
            "cortisol_C": 0.30, "adrenalina_A": 0.40, "melatonina_M": 0.20,
        }
        self.contexto: dict[str, Any] = {"market_phase": "desconocido", "señal_combinada": "LATERAL"}
        self._estado: dict[str, Any] = {"concentracion_actual": self.conc.copy()}
        self.capas = {}
        self.derivadas = {}
        self.macro_estados = {}
        self.dinamica_temporal = {}
        self.contexto_reciente = {}
        self.economic_feedback = {}
        self._conc_antes = self.conc.copy()
        self._derivadas_previas = {}
        self._fase_anterior = None
        self._persistencia_regimen = 0
        self._fase_desde_ts = None
        self._pendiente_dinamica = False
        self._cargar()

    def _cargar(self) -> None:
        # H-03: fail closed on corrupt JSON or on a present-but-invalid
        # integrity envelope, instead of silently falling back to defaults.
        # A missing file still means first run (defaults). A legacy file
        # without an envelope is accepted once and re-signed on next save.
        try:
            raw = self.output_path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return
        except OSError as exc:
            raise ValueError(f"hormonas.json ilegible: {exc}") from exc
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            raise ValueError(
                "hormonas.json corrupto: no es JSON válido; "
                "borre o restaure el archivo para reconstruir el estado"
            ) from exc
        if not isinstance(data, dict):
            raise ValueError("hormonas.json corrupto: el estado debe ser un objeto")
        _verify_state_integrity(data)
        try:
            loaded = data.get("concentracion_actual", {})
            if isinstance(loaded, dict):
                for name in self.conc:
                    if name in loaded:
                        self.conc[name] = float(np.clip(float(loaded[name]), 0.0, 1.0))
            if isinstance(data.get("contexto"), dict):
                self.contexto.update(data["contexto"])
            if isinstance(data.get("economic_feedback"), dict):
                self.economic_feedback = deepcopy(data["economic_feedback"])
            self.capas = {_k: deepcopy(data[_k]) for _k in ("percepcion_espacial", "giroscopio", "razon_anarmonica", "cognicion") if isinstance(data.get(_k), dict)}
            self.capas["cycle_id"] = data.get("cycle_id")
            self.capas["timestamp"] = data.get("timestamp_ciclo")
            if isinstance(data.get("derivadas_estado_dt"), dict):
                self.derivadas = deepcopy(data["derivadas_estado_dt"])
                self._derivadas_previas = deepcopy(self.derivadas)
            if isinstance(data.get("macro_estados_sinteticos"), dict):
                self.macro_estados = deepcopy(data["macro_estados_sinteticos"])
            if isinstance(data.get("dinamica_temporal"), dict):
                self.dinamica_temporal = deepcopy(data["dinamica_temporal"])
                _p = self.dinamica_temporal.get("persistencia_regimen", 0)
                self._persistencia_regimen = _p if isinstance(_p, int) else 0
                _ts = data.get("timestamp_ciclo")
                _tiempo = self.dinamica_temporal.get("tiempo_en_fase_segundos")
                if isinstance(_ts, (int, float)) and isinstance(_tiempo, (int, float)):
                    self._fase_desde_ts = _ts - _tiempo
            if isinstance(data.get("contexto_reciente"), dict):
                self.contexto_reciente = deepcopy(data["contexto_reciente"])
            self._fase_anterior = self.contexto.get("market_phase")
            self._estado = data
        except (TypeError, ValueError) as exc:
            raise ValueError("hormonas.json corrupto: concentraciones inválidas") from exc

    def actualizar(self, inputs: dict[str, Any]) -> dict[str, float]:
        """
        Avanza las concentraciones hormonales un paso homeostático.
        
        Física/Química (Eje HPA): dC/dt = S - lambda * C
        Donde S es la señal de estrés (sorpresa/gap) y lambda es la tasa de aclaramiento.
        En tiempo discreto: C_t = C_{t-1} + (S - lambda * C_{t-1}) * dt
        """
        sorpresa = min(abs(float(inputs.get("sorpresa", 0.0))), 2.0)
        gap = min(abs(float(inputs.get("gap", 0.0))), 0.05)
        inercia = min(abs(float(inputs.get("inercia", 0.0))), 1.0)
        cortisol = self.conc["cortisol_C"]
        self.conc["cortisol_C"] = float(np.clip(self.conc["cortisol_C"] + PARAMS["prod_C"] + PARAMS["beta1"] * sorpresa - PARAMS["decay_C"] * cortisol, 0.0, 1.0))
        self.conc["adrenalina_A"] = float(np.clip(self.conc["adrenalina_A"] + PARAMS["prod_A"] + PARAMS["beta2"] * gap + PARAMS["gamma1"] * cortisol - PARAMS["decay_A"] * self.conc["adrenalina_A"], 0.0, 1.0))
        self.conc["dopamina_D"] = float(np.clip(self.conc["dopamina_D"] + PARAMS["prod_D"] - PARAMS["alpha1"] * cortisol - PARAMS["decay_D"] * self.conc["dopamina_D"], 0.0, 1.0))
        self.conc["serotonina_S"] = float(np.clip(self.conc["serotonina_S"] + PARAMS["prod_S"] + PARAMS["lam"] * inercia - PARAMS["alpha2"] * cortisol - PARAMS["decay_S"] * self.conc["serotonina_S"], 0.0, 1.0))
        self.conc["oxitocina_O"] = float(np.clip(self.conc["oxitocina_O"] + PARAMS["prod_O"] - PARAMS["decay_O"] * self.conc["oxitocina_O"], 0.0, 1.0))
        self.conc["melatonina_M"] = float(np.clip(self.conc["melatonina_M"] + PARAMS["prod_M"] - PARAMS["decay_M"] * self.conc["melatonina_M"], 0.0, 1.0))
        return self.conc.copy()

    def guardar(self) -> dict[str, Any]:
        """Persist the current endocrine state atomically (H-03).

        Serialized with a lock file (flock), fsync of file and directory,
        0600 permissions, timezone-aware timestamp and, when a signing key
        is configured, an HMAC integrity envelope over the state body.
        """
        data = {
            "timestamp": datetime.now(UTC).isoformat(),
            "concentracion_actual": {key: round(float(_s(value)), 4) for key, value in self.conc.items()},
            "estres_critico": self.conc["cortisol_C"] > 0.7,
            "contexto": deepcopy(self.contexto),
            "economic_feedback": deepcopy(getattr(self, "economic_feedback", {})),
            "cycle_id": getattr(self, "capas", {}).get("cycle_id"),
            "timestamp_ciclo": getattr(self, "capas", {}).get("timestamp"),
            "derivadas_estado_dt": self._derivadas_para_guardar(),
            "macro_estados_sinteticos": deepcopy(getattr(self, "macro_estados", {})),
            "dinamica_temporal": deepcopy(getattr(self, "dinamica_temporal", {})),
            "contexto_reciente": deepcopy(getattr(self, "contexto_reciente", {})),
            "percepcion_espacial": deepcopy(getattr(self, "capas", {}).get("percepcion_espacial", {})),
            "giroscopio": deepcopy(getattr(self, "capas", {}).get("giroscopio", {})),
            "razon_anarmonica": deepcopy(getattr(self, "capas", {}).get("razon_anarmonica", {})),
            "cognicion": deepcopy(getattr(self, "capas", {}).get("cognicion", {})),
            "coherencia_cognitiva": self._vista_para_guardar("coherencia_cognitiva"),
            "prediccion_inmediata": self._vista_para_guardar("prediccion_inmediata"),
            "calidad_sensorial": self._vista_para_guardar("calidad_sensorial"),
            "estado_metacognitivo": self._vista_para_guardar("estado_metacognitivo"),
        }
        integrity = _sign_state(data)
        if integrity is not None:
            data["integrity"] = integrity
        self.output_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        lock_path = self.output_path.with_name(self.output_path.name + ".lock")
        lock_fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX)
            try:
                descriptor, temporary_name = tempfile.mkstemp(
                    prefix=f".{self.output_path.name}.",
                    suffix=".tmp",
                    dir=str(self.output_path.parent),
                )
                temporary_path = Path(temporary_name)
                try:
                    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                        json.dump(data, stream, indent=2, ensure_ascii=False, allow_nan=False)
                        stream.write("\n")
                        stream.flush()
                        os.fsync(stream.fileno())
                    temporary_path.replace(self.output_path)
                    os.chmod(self.output_path, 0o600)
                    directory_fd = os.open(str(self.output_path.parent), os.O_RDONLY)
                    try:
                        os.fsync(directory_fd)
                    finally:
                        os.close(directory_fd)
                except BaseException:
                    try:
                        temporary_path.unlink(missing_ok=True)
                    except OSError:
                        logger.debug("optional state path unavailable", exc_info=True)
                    raise
            finally:
                fcntl.flock(lock_fd, fcntl.LOCK_UN)
        finally:
            os.close(lock_fd)
        self._estado = data
        return deepcopy(data)


    def _actualizar_capas_derivadas(self):
        cog = self.capas.get("cognicion", {}) if isinstance(self.capas, dict) else {}
        coh = cog.get("coherencia", {}) if isinstance(cog, dict) else {}
        self.macro_estados = _macro_estados(self.conc, coh.get("disonancia") if isinstance(coh, dict) else None)
        if not getattr(self, "_pendiente_dinamica", False):
            return
        mapa = {"dO_dt": "oxitocina_O", "dD_dt": "dopamina_D", "dS_dt": "serotonina_S", "dC_dt": "cortisol_C", "dA_dt": "adrenalina_A", "dM_dt": "melatonina_M"}
        antes = getattr(self, "_conc_antes", {}) or {}
        derivadas = {dk: round(float(self.conc.get(ck, 0.0)) - float(antes.get(ck, self.conc.get(ck, 0.0))), 6) for dk, ck in mapa.items()}
        velocidad = math.sqrt(sum(v * v for v in derivadas.values()))
        aceleracion = math.sqrt(sum((derivadas[k] - float(self._derivadas_previas.get(k, 0.0))) ** 2 for k in derivadas))
        fase, ts = self.contexto.get("market_phase"), self.capas.get("timestamp")
        if fase == self._fase_anterior:
            self._persistencia_regimen += 1
        else:
            self._persistencia_regimen, self._fase_desde_ts = 1, ts
        tiempo = max(0, int(ts - self._fase_desde_ts)) if isinstance(ts, (int, float)) and isinstance(self._fase_desde_ts, (int, float)) else 0
        self.derivadas, self._derivadas_previas = derivadas, deepcopy(derivadas)
        self.dinamica_temporal = {"velocidad_cambio": round(velocidad, 6), "aceleracion_emocional": round(aceleracion, 6), "persistencia_regimen": self._persistencia_regimen, "tiempo_en_fase_segundos": tiempo, "volatilidad_interna": round(velocidad, 6), "unidad_derivadas": "delta_por_ciclo"}
        fases = list(self.contexto_reciente.get("ultimas_fases", []))
        if fase is not None and (not fases or fases[-1] != fase):
            fases.append(fase)
        transicion = self.contexto_reciente.get("ultima_transicion", "")
        if self._fase_anterior is not None and fase != self._fase_anterior:
            transicion = f"{self._fase_anterior}→{fase}"
        critico = ts if self.contexto.get("financial_risk_flags") else self.contexto_reciente.get("ultimo_evento_critico", 0)
        self.contexto_reciente = {"ultimas_fases": fases[-20:], "ultima_anomalia": self.contexto.get("financial_risk_flags") or None, "ultimo_evento_critico": critico, "ultima_transicion": transicion}
        self._fase_anterior, self._conc_antes, self._pendiente_dinamica = fase, self.conc.copy(), False

    def _derivadas_para_guardar(self):
        self._actualizar_capas_derivadas()
        return deepcopy(self.derivadas)

    def _vista_para_guardar(self, nombre):
        self._actualizar_capas_derivadas()
        return deepcopy(_vistas_cognitivas(self.capas, self.contexto).get(nombre, {}))

    def volcar_estado_quimico(self, inputs_entorno: dict[str, Any]) -> None:
        """Compatibility entry point used by the reasoning orchestrator."""
        perception = inputs_entorno.get("percepcion_espacial", {})
        self.contexto = inputs_entorno.get("contexto", self.contexto)
        self.economic_feedback = inputs_entorno.get("economic_feedback", {})
        self._conc_antes = self.conc.copy()
        self.capas = {
            "cycle_id": inputs_entorno.get("cycle_id"),
            "timestamp": inputs_entorno.get("timestamp"),
            "percepcion_espacial": deepcopy(inputs_entorno.get("percepcion_espacial", {})),
            "giroscopio": deepcopy(inputs_entorno.get("giroscopio", {})),
            "razon_anarmonica": deepcopy(inputs_entorno.get("razon_anarmonica", {})),
            "cognicion": deepcopy(inputs_entorno.get("cognicion", {})),
        }
        self._pendiente_dinamica = True
        # PRIORIDAD CUÁNTICA: Si la inferencia activa calculó la sorpresa, usamos esa.
        # Si no, caemos en el fallback heurístico del free_energy clásico.
        sorpresa_entrante = perception.get(
            "active_inference_surprise", 
            perception.get("free_energy", 0.0)
        )
        self.actualizar({
            "sorpresa": sorpresa_entrante,
            "gap": perception.get("gap_detectado", 0.0),
            "inercia": perception.get("inercia", 0.0),
        })
        self.guardar()

    def leer_estado_actual(self) -> dict[str, Any]:
        return deepcopy(self._estado)

    def recargar_desde_disco(self) -> dict[str, Any]:
        """Reload verified external concentration changes into this live instance."""
        if not self.output_path.exists():
            return deepcopy(self._estado)
        fresh = ProcesadorEndocrino(output_path=self.output_path)
        self.conc = deepcopy(fresh.conc)
        self._estado = deepcopy(fresh._estado)
        self._conc_antes = self.conc.copy()
        return deepcopy(self._estado)


def procesar_estado_integrado(inputs_entorno: dict[str, Any]) -> dict[str, Any]:
    """Compatibility API delegated to the canonical orchestrator transducer."""
    from REASON.orchestrator import _think_orchestrator

    transductor = _think_orchestrator.transductor
    transductor.volcar_estado_quimico(inputs_entorno)
    return transductor.leer_estado_actual()


def migrar_estado_legacy(output_path: Path | None = None) -> Path:
    """Back up an unsigned legacy state, then atomically migrate it to HMAC format.

    Migration is explicit and backup-preserving. Existing backups are never
    overwritten. The HMAC key is validated before any filesystem mutation.
    """
    target = (
        Path(output_path).expanduser().resolve()
        if output_path is not None
        else canonical_state_path()
    )
    # Validate key configuration before creating a backup or changing state.
    active_key_id, keys = _hormonas_keyring()
    lock_path = target.with_name(target.name + ".lock")
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock_fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        original = target.read_bytes()
        try:
            legacy = json.loads(original.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
            raise ValueError("hormonas.json corrupto: no se puede migrar") from exc
        if not isinstance(legacy, dict):
            raise ValueError("hormonas.json corrupto: el estado debe ser un objeto")
        if "integrity" in legacy:
            raise ValueError("hormonas.json ya contiene un sobre de integridad")
        concentrations = legacy.get("concentracion_actual")
        if not isinstance(concentrations, dict):
            raise ValueError("hormonas.json legacy sin concentracion_actual válida")

        canonical = json.dumps(
            legacy, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        ).encode("utf-8")
        signature = hmac.new(
            keys[active_key_id], canonical, hashlib.sha256
        ).hexdigest()
        migrated = dict(legacy)
        migrated["integrity"] = {
            "key_id": active_key_id,
            "alg": _INTEGRITY_ALG,
            "signature": signature,
        }
        serialized = (
            json.dumps(migrated, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
        ).encode("utf-8")

        backup = target.with_name(target.name + ".legacy.bak")
        backup_fd = os.open(
            str(backup), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600
        )
        try:
            with os.fdopen(backup_fd, "wb") as stream:
                stream.write(original)
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException:
            backup.unlink(missing_ok=True)
            raise

        descriptor, temporary_name = tempfile.mkstemp(
            prefix=f".{target.name}.", suffix=".migration.tmp",
            dir=str(target.parent),
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(serialized)
                stream.flush()
                os.fsync(stream.fileno())
            temporary.replace(target)
            os.chmod(target, 0o600)
            directory_fd = os.open(str(target.parent), os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
        return backup
    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        os.close(lock_fd)


class _LazyProcesador:
    """Load the shared hormonal processor only when it is first accessed."""

    def __init__(self) -> None:
        object.__setattr__(self, "_instance", None)

    def _get_instance(self) -> ProcesadorEndocrino:
        instance = object.__getattribute__(self, "_instance")
        if instance is None:
            instance = ProcesadorEndocrino()
            object.__setattr__(self, "_instance", instance)
        return instance

    def __getattr__(self, name: str) -> Any:
        return getattr(self._get_instance(), name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name == "_instance":
            object.__setattr__(self, name, value)
        else:
            setattr(self._get_instance(), name, value)


# Backward-compatible lazy singleton: importing the module does not touch disk.
procesador = _LazyProcesador()
TransductorEndocrino = ProcesadorEndocrino
