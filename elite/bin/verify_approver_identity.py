#!/usr/bin/env python3
"""Verify an Ed25519 approver-identity assertion.

Reads a JSON assertion (identity_assertion), an optional identity_context
(JSON), and verifies the Ed25519 signature + temporal window + nonce-replay
guard via APPROVER_IDENTITY_VERIFIER from AEX/DECISION/ordenes.py.

The verifier returns a dict {"verified": True, "subject": ..., "permissions": [...]}.
Any rejection raises PermissionError with a structured message.

Exit codes:
  0  verified
  1  rejected (invalid signature, expired, replay, etc.)
  2  usage/config error (missing file, bad JSON, missing pubkey env)

Env required:
  CHALAMANDRA_APPROVER_PUBLIC_KEY  hex-encoded 32-byte Ed25519 public key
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

from AEX.DECISION.ordenes import APPROVER_IDENTITY_VERIFIER


def _load_json(path_or_dash: str, label: str) -> dict:
    if path_or_dash == "-":
        raw = sys.stdin.read()
    else:
        raw = Path(path_or_dash).read_text(encoding="utf-8")
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label} is not valid JSON: {exc}") from exc
    if not isinstance(obj, dict):
        raise ValueError(f"{label} must be a JSON object, got {type(obj).__name__}")
    return obj


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="catedral verificar-firma",
        description="Verify an Ed25519 approver-identity assertion.",
    )
    parser.add_argument(
        "--assertion-file", required=True,
        help="Path to assertion JSON (or '-' to read from stdin)",
    )
    parser.add_argument(
        "--context-file", default=None,
        help="Optional path to identity_context JSON",
    )
    parser.add_argument(
        "--verify-at", type=int, default=None,
        help="Unix timestamp to compare exp/iat against (for replay of historical authorize)",
    )
    parser.add_argument(
        "--consume-nonce", action="store_true",
        help="Claim the nonce (authorization flow). Default is preflight.",
    )
    parser.add_argument(
        "--verify-replay", action="store_true",
        help="Historical replay: require nonce to have already been claimed.",
    )
    parser.add_argument(
        "--amount", type=float, default=0.0,
        help="Amount parameter for the verifier (currently unused in the body)",
    )
    args = parser.parse_args(argv)

    if not os.getenv("CHALAMANDRA_APPROVER_PUBLIC_KEY", "").strip():
        print(json.dumps({"verified": False, "error": "CHALAMANDRA_APPROVER_PUBLIC_KEY not set"}))
        return 2

    try:
        assertion = _load_json(args.assertion_file, "assertion")
    except (FileNotFoundError, ValueError) as exc:
        print(json.dumps({"verified": False, "error": str(exc)}))
        return 2

    context: dict = {}
    if args.context_file:
        try:
            context = _load_json(args.context_file, "context")
        except (FileNotFoundError, ValueError) as exc:
            print(json.dumps({"verified": False, "error": str(exc)}))
            return 2

    if args.verify_at is not None:
        context["verify_at"] = args.verify_at

    if args.consume_nonce and args.verify_replay:
        print(json.dumps({"verified": False, "error": "--consume-nonce and --verify-replay are mutually exclusive"}))
        return 2
    consume = True if args.consume_nonce else (False if args.verify_replay else None)

    try:
        result = APPROVER_IDENTITY_VERIFIER(
            identity_assertion=assertion,
            identity_context=context,
            amount=args.amount,
            consume_nonce=consume,
        )
    except PermissionError as exc:
        print(json.dumps({"verified": False, "error": str(exc)}, ensure_ascii=False))
        return 1
    except Exception as exc:
        print(json.dumps({"verified": False, "error": f"{type(exc).__name__}: {exc}"}, ensure_ascii=False))
        return 2

    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
