#!/usr/bin/env python3
"""Consume el Retorno Venoso Firmado de Agents y actualiza el economic_cycle."""
import argparse
import json
import os
import sys
from pathlib import Path

ELITE_DIR = Path(__file__).resolve().parents[1]
if str(ELITE_DIR) not in sys.path:
    sys.path.insert(0, str(ELITE_DIR))

from FEX.GOVERNANCE.economic_cycle import registrar_evento, ledger_path as default_ledger_path
from nacl.signing import VerifyKey
from nacl.exceptions import BadSignatureError


def verify_venous_event(event: dict) -> bool:
    public_hex = os.getenv("CHALAMANDRA_VERIFIER_PUBLIC_KEY", "")
    if len(public_hex) != 64:
        return False
    try:
        public_key = VerifyKey(bytes.fromhex(public_hex))
        signature = bytes.fromhex(event.pop("signature"))
        canonical = json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        public_key.verify(canonical, signature)
        return True
    except (BadSignatureError, ValueError, KeyError, TypeError):
        return False


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--venous-file", type=Path, required=True)
    parser.add_argument("--ledger-path", type=Path, default=default_ledger_path())
    args = parser.parse_args()

    if not args.venous_file.exists():
        print(json.dumps({"status": "error", "reason": "venous_file_not_found"}))
        return 2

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
            if not verify_venous_event(event):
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
            try:
                result = registrar_evento(
                    event_type,
                    payload,
                    path=args.ledger_path,
                    cycle_id=cycle_id,
                )
                if isinstance(result, str) and result == cycle_id:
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
