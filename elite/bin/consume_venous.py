"""Consumidor venoso seguro: verifica, deduplica, aplica y refirma.

El feedback externo entra como cambio validado. Nunca escribe hormonas.json
sin verificar el envelope HMAC ni deja el cuerpo modificado con firma vieja.
"""
from __future__ import annotations

import fcntl
import hashlib
import hmac
import json
import math
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

from OPTIMIZE.procesador import _INTEGRITY_ALG, _hormonas_keyring
from OPTIMIZE.state_paths import canonical_state_path

ALIASES = {
    "oxitocina": "oxitocina_O",
    "oxitocina_O": "oxitocina_O",
    "dopamina": "dopamina_D",
    "dopamina_D": "dopamina_D",
    "serotonina": "serotonina_S",
    "serotonina_S": "serotonina_S",
    "cortisol": "cortisol_C",
    "cortisol_C": "cortisol_C",
    "adrenalina": "adrenalina_A",
    "adrenalina_A": "adrenalina_A",
    "melatonina": "melatonina_M",
    "melatonina_M": "melatonina_M",
    # Observacion transitoria para flujo neural. El procesador no la
    # incorpora a su dinamica de seis hormonas y desaparece al guardar.
    "noradrenalina": "noradrenalina_N",
    "noradrenalina_N": "noradrenalina_N",
}
MAX_APPLIED_IDS = 1000

def _canonical_bytes(body: dict[str, Any]) -> bytes:
    return json.dumps(
        body,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

def _signature(body: dict[str, Any], active_id: str, keys: dict[str, bytes]) -> str:
    return hmac.new(keys[active_id], _canonical_bytes(body), hashlib.sha256).hexdigest()

def _verify_signed(state: Any, keys: dict[str, bytes], label: str) -> dict[str, Any]:
    if not isinstance(state, dict):
        raise ValueError(f"{label} corrupto: el estado debe ser un objeto")
    integrity = state.get("integrity")
    if not isinstance(integrity, dict):
        raise PermissionError(f"{label} sin envelope de integridad; consumo bloqueado")
    key_id = integrity.get("key_id")
    alg = integrity.get("alg")
    signature = integrity.get("signature")
    if alg != _INTEGRITY_ALG or key_id not in keys or not isinstance(signature, str):
        raise PermissionError(f"{label} con integridad no verificable; consumo bloqueado")
    body = {key: value for key, value in state.items() if key != "integrity"}
    expected = hmac.new(keys[key_id], _canonical_bytes(body), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise PermissionError(f"{label} con HMAC invalido; consumo bloqueado")
    return body

def _signed(body: dict[str, Any], active_id: str, keys: dict[str, bytes]) -> dict[str, Any]:
    return {
        **body,
        "integrity": {
            "key_id": active_id,
            "alg": _INTEGRITY_ALG,
            "signature": _signature(body, active_id, keys),
        },
    }

def _atomic_write(path: Path, payload: bytes) -> None:
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=str(path.parent),
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, 0o600)
        temporary.replace(path)
        directory_fd = os.open(str(path.parent), os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise

def _ids_from(body: dict[str, Any], label: str) -> list[str]:
    ids = body.get("venous_applied_ids", [])
    if not isinstance(ids, list) or any(not isinstance(item, str) or not item for item in ids):
        raise ValueError(f"{label} con venous_applied_ids invalido")
    return ids

def _read_sidecar(path: Path, keys: dict[str, bytes]) -> list[str]:
    if not path.exists():
        return []
    state = json.loads(path.read_text(encoding="utf-8"))
    body = _verify_signed(state, keys, "sidecar venoso")
    return _ids_from(body, "sidecar venoso")

def _event_id(event: dict[str, Any], payload: dict[str, Any], delta: dict[str, Any]) -> str:
    for source in (event, payload):
        for key in ("event_id", "idempotency_key"):
            value = source.get(key)
            if value is not None:
                return f"{key}:{value}"
    cycle_id = event.get("cycle_id", payload.get("cycle_id"))
    if cycle_id is not None:
        digest = hashlib.sha256(_canonical_bytes(delta)).hexdigest()
        return f"cycle:{cycle_id}:{digest}"
    digest = hashlib.sha256(_canonical_bytes(event)).hexdigest()
    return f"event:{digest}"

def _finite_float(value: Any, label: str) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{label} debe ser numerico finito")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} debe ser numerico finito") from exc
    if not math.isfinite(number):
        raise ValueError(f"{label} debe ser numerico finito")
    return number

def apply_venous(venous_path: Path, state_path: Path | None = None) -> int:
    venous_path = Path(venous_path)
    if not venous_path.exists():
        return 0

    resolved_state = (
        Path(state_path).expanduser().resolve()
        if state_path is not None
        else canonical_state_path()
    )
    if not resolved_state.exists():
        raise FileNotFoundError(
            "hormonas.json no existe; inicializa CatedralX o migra el estado legacy antes de consumir feedback"
        )

    active_id, keys = _hormonas_keyring()
    resolved_state.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock_path = resolved_state.with_name(resolved_state.name + ".lock")
    lock_fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(lock_fd, fcntl.LOCK_EX)
        state = json.loads(resolved_state.read_text(encoding="utf-8"))
        body = _verify_signed(state, keys, "hormonas.json")
        concentrations = body.get("concentracion_actual")
        if not isinstance(concentrations, dict):
            raise ValueError("hormonas.json sin concentracion_actual valida")

        sidecar_path = resolved_state.with_name(
            resolved_state.name + ".venous_applied.json"
        )
        applied_ids = list(
            dict.fromkeys(
                [
                    *_ids_from(body, "hormonas.json"),
                    *_read_sidecar(sidecar_path, keys),
                ]
            )
        )
        seen = set(applied_ids)
        applied = 0
        changed = False

        for raw_line in venous_path.read_text(encoding="utf-8").splitlines():
            if not raw_line.strip():
                continue
            event = json.loads(raw_line)
            if not isinstance(event, dict):
                raise ValueError("evento venoso invalido: debe ser un objeto")
            if event.get("event_type") != "feedback":
                continue
            payload = event.get("payload") or {}
            if not isinstance(payload, dict):
                raise ValueError("evento venoso invalido: payload debe ser un objeto")
            delta = payload.get("hormone_delta") or {}
            if not isinstance(delta, dict):
                raise ValueError("evento venoso invalido: hormone_delta debe ser un objeto")

            event_id = _event_id(event, payload, delta)
            if event_id in seen:
                continue

            valid_delta: dict[str, float] = {}
            for raw_key, raw_value in delta.items():
                key = ALIASES.get(raw_key)
                if key is None:
                    continue
                value = _finite_float(raw_value, f"hormone_delta.{raw_key}")
                valid_delta[key] = valid_delta.get(key, 0.0) + value

            if valid_delta:
                for key, value in valid_delta.items():
                    current = _finite_float(
                        concentrations.get(key, 0.5),
                        f"concentracion_actual.{key}",
                    )
                    concentrations[key] = max(0.0, min(1.0, current + value))
                applied += 1

            seen.add(event_id)
            applied_ids.append(event_id)
            changed = True

        if changed:
            applied_ids = applied_ids[-MAX_APPLIED_IDS:]
            body["venous_applied_ids"] = applied_ids
            _atomic_write(
                resolved_state,
                (
                    json.dumps(
                        _signed(body, active_id, keys),
                        indent=2,
                        ensure_ascii=False,
                        allow_nan=False,
                    )
                    + "\n"
                ).encode("utf-8"),
            )
            sidecar_body = {"venous_applied_ids": applied_ids}
            _atomic_write(
                sidecar_path,
                (
                    json.dumps(
                        _signed(sidecar_body, active_id, keys),
                        indent=2,
                        ensure_ascii=False,
                        allow_nan=False,
                    )
                    + "\n"
                ).encode("utf-8"),
            )
        return applied
    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        os.close(lock_fd)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("uso: consume_venous.py <path/to/.venous.jsonl>")
    count = apply_venous(Path(sys.argv[1]))
    print(f"aplicados: {count} eventos")
