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
