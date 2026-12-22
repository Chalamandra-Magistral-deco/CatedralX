#!/usr/bin/env python3
"""Consume el Retorno Venoso Firmado de Agents y actualiza el economic_cycle.

Separación de claves (CRYPTO-L1):
- CHALAMANDRA_VERIFIER_PUBLIC_KEY autentica al verifier que autoriza decisiones.
- CHALAMANDRA_VENOUS_PUBLIC_KEY autentica el retorno venoso firmado por Agents.
No hay fallback entre ambas. Si la clave venosa falta, es inválida o coincide
con la del verifier, el consumidor falla cerrado antes de tocar el ledger.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ELITE_DIR = Path(__file__).resolve().parents[1]
if str(ELITE_DIR) not in sys.path:
    sys.path.insert(0, str(ELITE_DIR))

from nacl.exceptions import BadSignatureError
from nacl.signing import VerifyKey

VENOUS_PUBLIC_KEY_ENV = "CHALAMANDRA_VENOUS_PUBLIC_KEY"
VERIFIER_PUBLIC_KEY_ENV = "CHALAMANDRA_VERIFIER_PUBLIC_KEY"

def _normalize_public_hex(value: str) -> str:
    return value.strip().lower()

def load_venous_verify_key() -> VerifyKey:
    venous_hex = _normalize_public_hex(os.getenv(VENOUS_PUBLIC_KEY_ENV, ""))
    if len(venous_hex) != 64:
        raise ValueError(
            f"{VENOUS_PUBLIC_KEY_ENV} no está configurada o no es hex de 32 bytes"
        )
    verifier_hex = _normalize_public_hex(os.getenv(VERIFIER_PUBLIC_KEY_ENV, ""))
    if verifier_hex and verifier_hex == venous_hex:
        raise ValueError(
            f"{VENOUS_PUBLIC_KEY_ENV} debe ser distinta de {VERIFIER_PUBLIC_KEY_ENV}"
        )
    try:
        return VerifyKey(bytes.fromhex(venous_hex))
    except ValueError as exc:
        raise ValueError(f"{VENOUS_PUBLIC_KEY_ENV} no es hex válido") from exc

def _canonical_event_bytes(event: dict) -> bytes:
    unsigned = {key: value for key, value in event.items() if key != "signature"}
    return json.dumps(
        unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")

def verify_venous_event(event: dict, verify_key: VerifyKey | None = None) -> bool:
    if not isinstance(event, dict):
        return False
    try:
        key = verify_key if verify_key is not None else load_venous_verify_key()
        signature_hex = event.get("signature")
        if not isinstance(signature_hex, str) or len(signature_hex.strip()) != 128:
            return False
        signature = bytes.fromhex(signature_hex.strip())
        key.verify(_canonical_event_bytes(event), signature)
        return True
    except (BadSignatureError, ValueError, KeyError, TypeError):
        return False

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--venous-file", type=Path, required=True)
    parser.add_argument("--ledger-path", type=Path, default=None)
    args = parser.parse_args()

    try:
        verify_key = load_venous_verify_key()
    except ValueError as exc:
        print(json.dumps({
            "status": "error",
            "reason": "venous_key_config_invalid",
            "detail": str(exc),
        }, ensure_ascii=False))
        return 2

    if not args.venous_file.exists():
        print(json.dumps({"status": "error", "reason": "venous_file_not_found"}))
        return 2

    from FEX.GOVERNANCE.economic_cycle import (
        registrar_evento,
        ledger_path as default_ledger_path,
    )

    ledger_path = args.ledger_path or default_ledger_path()
    existing_events: dict[tuple[str, str], dict] = {}
    if ledger_path.exists():
        with ledger_path.open("r", encoding="utf-8") as lf:
            for raw in lf:
                if not raw.strip():
                    continue
                row = json.loads(raw)
                cid = row.get("cycle_id")
                etype = row.get("event_type")
                if isinstance(cid, str) and isinstance(etype, str):
                    existing_events[(cid, etype)] = row.get("payload", {})
    applied = 0
    skipped = 0
    conflicts = 0
    errors = []

    with args.venous_file.open("r", encoding="utf-8") as f:
        for line_num, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                errors.append(f"line_{line_num}_invalid_json")
                continue
            if not verify_venous_event(event, verify_key):
                errors.append(f"line_{line_num}_signature_invalid")
                continue
            cycle_id = event.get("cycle_id")
            event_type = event.get("event_type")
            payload = event.get("payload")
            if not isinstance(cycle_id, str) or not cycle_id:
                errors.append(f"line_{line_num}_missing_cycle_id")
                continue
            if not isinstance(event_type, str) or not event_type or not isinstance(payload, dict):
                errors.append(f"line_{line_num}_invalid_payload")
                continue
            key = (cycle_id, event_type)
            if key in existing_events:
                if existing_events[key] == payload:
                    skipped += 1
                else:
                    conflicts += 1
                    errors.append(f"line_{line_num}_conflict")
                continue
            try:
                result = registrar_evento(
                    event_type,
                    payload,
                    path=ledger_path,
                    cycle_id=cycle_id,
                )
                if isinstance(result, str) and result == cycle_id:
                    existing_events[key] = payload
                    applied += 1
                elif isinstance(result, dict):
                    status = result.get("status")
                    if status == "applied":
                        applied += 1
                    elif status == "skipped_idempotent":
                        skipped += 1
                    elif status == "conflict":
                        conflicts += 1
                        errors.append(f"line_{line_num}_conflict")
                    else:
                        errors.append(f"line_{line_num}_unknown_result")
                else:
                    errors.append(f"line_{line_num}_unknown_result")
            except Exception as exc:
                errors.append(f"line_{line_num}_{type(exc).__name__}")

    print(json.dumps({
        "status": "ok" if not errors else "partial",
        "applied": applied,
        "skipped_idempotent": skipped,
        "conflicts": conflicts,
        "errors": errors,
    }, ensure_ascii=False, indent=2))
    return 0 if not errors else 1

if __name__ == "__main__":
    raise SystemExit(main())
