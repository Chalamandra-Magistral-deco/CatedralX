import importlib.util
import json
from pathlib import Path

import pytest
from nacl.signing import SigningKey

MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "elite" / "bin" / "reconcile_venous_feedback.py"
)
spec = importlib.util.spec_from_file_location(
    "reconcile_venous_feedback", MODULE_PATH
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

VERIFIER_KEY = SigningKey(bytes(range(32)))
VENOUS_KEY = SigningKey(bytes(range(64, 96)))

def signed_event(signing_key, **overrides):
    event = {
        "cycle_id": "cycle-test-001",
        "event_type": "feedback",
        "payload": {"outcome": "accepted", "candidate_id": "cand-001"},
    }
    event.update(overrides)
    canonical = json.dumps(
        event, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    event["signature"] = signing_key.sign(canonical).signature.hex()
    return event

@pytest.fixture(autouse=True)
def venous_env(monkeypatch):
    monkeypatch.setenv(
        "CHALAMANDRA_VENOUS_PUBLIC_KEY",
        VENOUS_KEY.verify_key.encode().hex(),
    )
    monkeypatch.setenv(
        "CHALAMANDRA_VERIFIER_PUBLIC_KEY",
        VERIFIER_KEY.verify_key.encode().hex(),
    )

def test_accepts_venous_signature():
    assert module.verify_venous_event(signed_event(VENOUS_KEY)) is True

def test_rejects_verifier_signature():
    # Regresión CRYPTO-L1: el verifier autoriza, no firma el retorno venoso.
    assert module.verify_venous_event(signed_event(VERIFIER_KEY)) is False

def test_no_fallback_to_verifier_when_venous_key_missing(monkeypatch):
    monkeypatch.delenv("CHALAMANDRA_VENOUS_PUBLIC_KEY", raising=False)
    with pytest.raises(ValueError):
        module.load_venous_verify_key()
    assert module.verify_venous_event(signed_event(VERIFIER_KEY)) is False

def test_rejects_same_key_for_venous_and_verifier(monkeypatch):
    monkeypatch.setenv(
        "CHALAMANDRA_VENOUS_PUBLIC_KEY",
        VERIFIER_KEY.verify_key.encode().hex(),
    )
    with pytest.raises(ValueError):
        module.load_venous_verify_key()
    assert module.verify_venous_event(signed_event(VERIFIER_KEY)) is False

def test_does_not_mutate_event():
    event = signed_event(VENOUS_KEY)
    signature = event["signature"]
    assert module.verify_venous_event(event) is True
    assert event["signature"] == signature

def test_rejects_tampered_payload():
    event = signed_event(VENOUS_KEY)
    event["payload"]["outcome"] = "rejected"
    assert module.verify_venous_event(event) is False

def _ledger_row(event_type, payload):
    return {
        "schema_version": 1,
        "event_id": f"test-{event_type}",
        "cycle_id": "cycle-test-001",
        "event_type": event_type,
        "recorded_at_epoch": 1760000000,
        "payload": payload,
        "controls": {"money_moved": False},
    }

def _run_cli(monkeypatch, capsys, tmp_path, ledger_rows, venous_events):
    import sys
    ledger = tmp_path / "impact_cycle.jsonl"
    venous = tmp_path / "impact_cycle.jsonl.venous.jsonl"
    ledger.write_text(
        "".join(json.dumps(r) + "\n" for r in ledger_rows), encoding="utf-8"
    )
    venous.write_text(
        "".join(json.dumps(e) + "\n" for e in venous_events), encoding="utf-8"
    )
    before = ledger.read_bytes()
    monkeypatch.setattr(sys, "argv", [
        "reconcile_venous_feedback.py",
        "--venous-file", str(venous),
        "--ledger-path", str(ledger),
    ])
    code = module.main()
    result = json.loads(capsys.readouterr().out)
    return code, result, ledger, before

VERIFY_PAYLOAD = {
    "evidence": "e", "result": "r",
    "verified_at": "2026-12-20T00:00:00+00:00",
}
FEEDBACK_PAYLOAD = {"lesson": "l", "next_action": "n"}

def _venous_pair():
    return [
        signed_event(VENOUS_KEY, event_type="verify", payload=dict(VERIFY_PAYLOAD)),
        signed_event(VENOUS_KEY, event_type="feedback", payload=dict(FEEDBACK_PAYLOAD)),
    ]

def test_cli_rerun_is_idempotent(monkeypatch, capsys, tmp_path):
    rows = [
        _ledger_row("verify", dict(VERIFY_PAYLOAD)),
        _ledger_row("feedback", dict(FEEDBACK_PAYLOAD)),
    ]
    code, result, ledger, before = _run_cli(
        monkeypatch, capsys, tmp_path, rows, _venous_pair()
    )
    assert code == 0
    assert result["applied"] == 0
    assert result["skipped_idempotent"] == 2
    assert result["errors"] == []
    assert ledger.read_bytes() == before

def test_cli_conflict_on_different_payload(monkeypatch, capsys, tmp_path):
    rows = [
        _ledger_row("verify", dict(VERIFY_PAYLOAD)),
        _ledger_row("feedback", {"lesson": "otra", "next_action": "n"}),
    ]
    code, result, ledger, before = _run_cli(
        monkeypatch, capsys, tmp_path, rows, _venous_pair()
    )
    assert code == 1
    assert result["skipped_idempotent"] == 1
    assert result["conflicts"] == 1
    assert result["errors"] == ["line_2_conflict"]
    assert ledger.read_bytes() == before

def test_cli_duplicate_line_in_same_file(monkeypatch, capsys, tmp_path):
    rows = [_ledger_row("authorize", {"approved": True})]
    event = signed_event(
        VENOUS_KEY, event_type="verify", payload=dict(VERIFY_PAYLOAD)
    )
    code, result, ledger, before = _run_cli(
        monkeypatch, capsys, tmp_path, rows, [event, dict(event)]
    )
    assert code == 0
    assert result["applied"] == 1
    assert result["skipped_idempotent"] == 1
    lines = [json.loads(l) for l in ledger.read_text().splitlines() if l.strip()]
    assert [r["event_type"] for r in lines] == ["authorize", "verify"]


def test_rejects_non_dict_event():
    """P2 #1: no crash si event no es dict. Cualquier JSON válido no-objeto."""
    key = VENOUS_KEY.verify_key
    for bad in (None, "str", 42, [], {}, 3.14):
        assert module.verify_venous_event(bad, verify_key=key) is False
