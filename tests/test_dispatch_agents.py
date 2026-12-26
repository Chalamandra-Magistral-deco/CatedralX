import base64
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "elite" / "bin" / "dispatch_agents.py"
SPEC = importlib.util.spec_from_file_location("dispatch_agents", SCRIPT)
dispatch_agents = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(dispatch_agents)


def decode_segment(segment: str) -> dict:
    padding = "=" * (-len(segment) % 4)
    return json.loads(base64.urlsafe_b64decode(segment + padding))


class FakeResponse:
    status = 202

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, amount=-1):
        return b'{"run_id":"run-test-1","status":"queued","trace_id":"trace-test-1"}'


def test_dispatch_task_posts_payload_with_scoped_short_lived_jwt(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["body"] = json.loads(request.data.decode("utf-8"))
        captured["authorization"] = request.headers["Authorization"]
        captured["idempotency_key"] = request.headers.get("Idempotency-key")
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(dispatch_agents, "urlopen", fake_urlopen)
    payload = {
        "historical_prices": [100.0 + index * 0.01 for index in range(30)],
        "current_price": 100.29,
        "observed_at": "2026-10-27T20:00:00+00:00",
        "source": "test_fixture",
    }
    result = dispatch_agents.dispatch_task(
        "financial_analysis",
        payload,
        "http://127.0.0.1:8766",
        "a-long-test-only-jwt-secret",
        timeout=3,
        idempotency_key="catedralx-cycle-test-1",
        attach_hormones=False,
    )

    assert result["status"] == "queued"
    assert captured["url"] == "http://127.0.0.1:8766/internal/v1/orchestration/runs"
    assert captured["body"]["payload"] == payload
    assert captured["body"]["objective"] == "financial_analysis"
    assert captured["body"]["permissions"] == {"allowed_tools": [], "side_effects": "none"}
    assert captured["idempotency_key"] == "catedralx-cycle-test-1"

    token = captured["authorization"].removeprefix("Bearer ")
    header = decode_segment(token.split(".")[0])
    claims = decode_segment(token.split(".")[1])
    assert header == {"alg": "HS256", "typ": "JWT"}
    assert claims["scope"] == "orchestration:run"
    assert claims["sub"] == "catedralx-service"
    assert claims["exp"] - claims["iat"] == 60


def test_cli_uses_dedicated_catedralx_service_secret(monkeypatch, tmp_path, capsys):
    captured = {}
    payload_file = tmp_path / "payload.json"
    payload_file.write_text('{"fixture": true}', encoding="utf-8")

    def fake_dispatch_task(objective, payload, api_url, secret, **kwargs):
        captured.update(objective=objective, payload=payload, secret=secret, api_url=api_url)
        return {"status": "queued", "run_id": "run-test", "task_id": "task-test"}

    monkeypatch.setattr(dispatch_agents, "dispatch_task", fake_dispatch_task)
    monkeypatch.setenv("CHALAMANDRA_JWT_SECRET", "general-key-must-not-be-used")
    monkeypatch.setenv("CHALAMANDRA_CATEDRALX_JWT_SECRET", "dedicated-service-test-key")
    monkeypatch.setattr("sys.argv", [str(SCRIPT), "--objective", "synthetic_review",
                                     "--payload-file", str(payload_file),
                                     "--api-url", "http://127.0.0.1:8766"])

    assert dispatch_agents.main() == 0
    assert captured["secret"] == "dedicated-service-test-key"
    assert captured["secret"] != "general-key-must-not-be-used"
    assert captured["payload"] == {"fixture": True}
    assert '"status": "queued"' in capsys.readouterr().out


def test_dispatch_sends_w3c_traceparent(monkeypatch):
    captured = {}

    class Response:
        status = 202
        def __enter__(self): return self
        def __exit__(self, *args): return False
        def read(self, amount=-1): return b'{"status":"queued","run_id":"r1","task_id":"t1"}'

    def fake_urlopen(request, timeout=5.0):
        captured["traceparent"] = request.headers.get("Traceparent")
        return Response()

    monkeypatch.setattr(dispatch_agents, "urlopen", fake_urlopen)
    parent = "00-12345678901234567890123456789012-1234567890123456-01"
    dispatch_agents.dispatch_task(
        "test", {}, "http://127.0.0.1:8766", "secret-for-test-only",
        traceparent=parent,
    )
    assert captured["traceparent"] == parent


def test_dispatch_rejects_invalid_w3c_traceparent():
    with pytest.raises(ValueError, match="traceparent"):
        dispatch_agents.dispatch_task(
            "test", {}, "http://127.0.0.1:8766", "secret-for-test-only",
            traceparent="00-invalid",
        )

def test_dispatch_requires_jwt_secret():
    with pytest.raises(ValueError, match="CHALAMANDRA_CATEDRALX_JWT_SECRET"):
        dispatch_agents.dispatch_task(
            "financial_analysis", {}, "http://127.0.0.1:8766", ""
        )


def test_dispatch_rejects_non_loopback_plain_http():
    with pytest.raises(ValueError, match="loopback"):
        dispatch_agents._validate_api_url("http://8.8.8.8:8766")


def _mock_private_candidate_dns(monkeypatch):
    monkeypatch.setattr(
        dispatch_agents.socket,
        "getaddrinfo",
        lambda host, port, type: [
            (dispatch_agents.socket.AF_INET, dispatch_agents.socket.SOCK_STREAM, 6, "", ("172.24.0.2", port))
        ],
    )


def test_private_network_http_requires_explicit_opt_in(monkeypatch):
    _mock_private_candidate_dns(monkeypatch)
    monkeypatch.delenv("CHALAMANDRA_API_ALLOW_PRIVATE_HTTP", raising=False)

    with pytest.raises(ValueError, match="loopback"):
        dispatch_agents._validate_api_url("http://candidate-api:8766")


def test_private_network_http_allowed_only_with_explicit_opt_in(monkeypatch):
    _mock_private_candidate_dns(monkeypatch)
    monkeypatch.setenv("CHALAMANDRA_API_ALLOW_PRIVATE_HTTP", "true")

    assert (
        dispatch_agents._validate_api_url("http://candidate-api:8766")
        == "http://candidate-api:8766"
    )


def test_private_http_opt_in_still_rejects_public_destination(monkeypatch):
    monkeypatch.setenv("CHALAMANDRA_API_ALLOW_PRIVATE_HTTP", "true")

    with pytest.raises(ValueError, match="loopback"):
        dispatch_agents._validate_api_url("http://8.8.8.8:8766")


def test_dispatch_rejects_url_credentials():
    with pytest.raises(ValueError, match="no admite credenciales"):
        dispatch_agents._validate_api_url("http://user:pass@127.0.0.1:8766")


def _write_approved_cycle(path: Path, cycle_id: str, *, approved: bool = True) -> None:
    events = [
        ("measure", {
            "metric": "qualified_leads",
            "source": "crm_export_test",
            "period": "2026-10",
            "unit": "leads",
            "formula": "count_unique",
            "value": 12,
            "observed_at": "2026-10-27T12:00:00Z",
        }),
        ("evaluate", {
            "assessment": "Volumen insuficiente para el objetivo",
            "evidence": "crm_export_test; muestra sintética",
        }),
        ("propose", {
            "proposal": "Analizar las consultas y objeciones para priorizar una página de producto",
            "expected_outcome": "Generar un candidato de mejora respaldado por evidencia",
            "verification_plan": "Comparar leads cualificados por fuente antes y después",
        }),
        ("authorize", {
            "approved": approved,
            "approver": "owner-test",
            "rationale": "Prueba aislada; solo análisis y generación de candidatos",
            "identity_assertion": {"signed": "test-only-assertion"},
        }),
    ]
    path.write_text(
        "".join(
            json.dumps({
                "schema_version": 1,
                "event_id": f"event-{index}",
                "cycle_id": cycle_id,
                "event_type": kind,
                "payload": payload,
                "controls": {
                    "human_approval_required": kind == "authorize",
                    "money_moved": False,
                    "trading_enabled": False,
                    "automatic_retraining": False,
                },
            }) + "\n"
            for index, (kind, payload) in enumerate(events)
        ),
        encoding="utf-8",
    )


@pytest.fixture
def trusted_cycle_identity(monkeypatch):
    from AEX.DECISION import ordenes
    monkeypatch.setattr(
        ordenes, "APPROVER_IDENTITY_VERIFIER",
        lambda assertion, decision, price: {
            "verified": assertion == {"signed": "test-only-assertion"},
            "subject": "owner-test",
            "permissions": ["economic_cycle_authorize"],
        },
    )


def test_load_authorized_proposal_from_catedralx_ledger(tmp_path, trusted_cycle_identity):
    ledger = tmp_path / "impact.jsonl"
    _write_approved_cycle(ledger, "cycle-approved")

    proposal = dispatch_agents.load_authorized_proposal(ledger, "cycle-approved")

    assert proposal["origin"] == "CatedralX.FEX.GOVERNANCE.economic_cycle"
    assert proposal["cycle_id"] == "cycle-approved"
    assert proposal["proposal"]["expected_outcome"].startswith("Generar")
    assert proposal["authorization"]["approved"] is True
    assert proposal["authorization"]["identity_verified"] is True
    assert proposal["authorization"]["approver"] == "owner-test"
    assert "identity_assertion" not in proposal["authorization"]
    assert proposal["trading_enabled"] is False
    assert proposal["execution_boundary"]["independent_acceptance_required"] is True
    assert "ad_spend" in proposal["execution_boundary"]["prohibited"]


def test_load_proposal_fails_closed_without_human_approval(tmp_path, trusted_cycle_identity):
    ledger = tmp_path / "impact.jsonl"
    _write_approved_cycle(ledger, "cycle-pending", approved=False)

    with pytest.raises(ValueError, match="autorización humana"):
        dispatch_agents.load_authorized_proposal(ledger, "cycle-pending")


def test_load_proposal_rejects_cycle_after_authorize_or_missing_stages(tmp_path, trusted_cycle_identity):
    ledger = tmp_path / "impact.jsonl"
    _write_approved_cycle(ledger, "cycle-approved")
    with ledger.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({
            "schema_version": 1,
            "event_id": "event-5",
            "cycle_id": "cycle-approved",
            "event_type": "verify",
            "payload": {"result": "already verified"},
        }) + "\n")

    with pytest.raises(ValueError, match="sin etapas adicionales"):
        dispatch_agents.load_authorized_proposal(ledger, "cycle-approved")


def test_load_proposal_fails_closed_without_identity_verifier(tmp_path, monkeypatch):
    from AEX.DECISION import ordenes
    monkeypatch.setattr(ordenes, "APPROVER_IDENTITY_VERIFIER", None)
    ledger = tmp_path / "impact.jsonl"
    _write_approved_cycle(ledger, "cycle-no-verifier")
    with pytest.raises(PermissionError, match="APPROVER_IDENTITY_VERIFIER"):
        dispatch_agents.load_authorized_proposal(ledger, "cycle-no-verifier")


def test_load_proposal_rejects_subject_mismatch_and_missing_permission(tmp_path, monkeypatch):
    from AEX.DECISION import ordenes
    ledger = tmp_path / "impact.jsonl"
    _write_approved_cycle(ledger, "cycle-bad-identity")
    monkeypatch.setattr(ordenes, "APPROVER_IDENTITY_VERIFIER", lambda *args: {
        "verified": True, "subject": "different-person",
        "permissions": ["economic_cycle_authorize"],
    })
    with pytest.raises(PermissionError, match="no coincide"):
        dispatch_agents.load_authorized_proposal(ledger, "cycle-bad-identity")
    monkeypatch.setattr(ordenes, "APPROVER_IDENTITY_VERIFIER", lambda *args: {
        "verified": True, "subject": "owner-test", "permissions": [],
    })
    with pytest.raises(PermissionError, match="carece"):
        dispatch_agents.load_authorized_proposal(ledger, "cycle-bad-identity")
    monkeypatch.setattr(ordenes, "APPROVER_IDENTITY_VERIFIER", lambda *args: {
        "verified": False, "subject": "owner-test",
        "permissions": ["economic_cycle_authorize"],
    })
    with pytest.raises(PermissionError, match="no verificada"):
        dispatch_agents.load_authorized_proposal(ledger, "cycle-bad-identity")


# ─── K1-DISP-IDEM: validación del formato de Idempotency-Key ───
# G^T: antes de este test no había ningún negativo. Cierra el hueco
# detectado en E2.20 (código crítico sin invariante ni protección de test).

@pytest.mark.parametrize("bad_key,reason", [
    ("short",               "< 8 chars"),
    ("a" * 129,             "> 128 chars"),
    ("valid-key\rwith-cr",  "contiene CR"),
    ("valid-key\nwith-lf",  "contiene LF"),
    ("     ",               "solo espacios (strip vacío)"),
])
def test_idempotency_key_rejects_invalid_format(bad_key, reason):
    """K1-DISP-IDEM: 5 casos de rechazo por formato (dispatch_agents.py:168-175)."""
    from elite.bin import dispatch_agents
    with pytest.raises(ValueError, match="entre 8 y 128"):
        dispatch_agents.dispatch_task(
            objective="test",
            payload={},
            api_url="http://127.0.0.1:1",   # puerto muerto: nunca llega al HTTP
            secret="test-secret-" + "x" * 20,
            idempotency_key=bad_key,
        )


@pytest.mark.parametrize("good_key", [
    "12345678",            # 8 exacto
    "a" * 128,             # 128 exacto
    "catedralx-economic-cycle:test-001",
])
def test_idempotency_key_accepts_valid_format(good_key):
    """K1-DISP-IDEM: límites 8 y 128 inclusive, y clave con formato de fallback."""
    from elite.bin import dispatch_agents
    try:
        dispatch_agents.dispatch_task(
            objective="test",
            payload={},
            api_url="http://127.0.0.1:1",
            secret="test-secret-" + "x" * 20,
            idempotency_key=good_key,
        )
    except ValueError as e:
        # Si ValueError aparece, NO debe ser por formato (sería bug del validador)
        assert "entre 8 y 128" not in str(e), f"{good_key!r} debería pasar validación: {e}"
    except Exception:
        pass  # fallo de red/timeout esperado tras la validación


def test_idempotency_key_fallback_when_none():
    """K1-DISP-IDEM: dispatch_authorized_cycles usa fallback determinista."""
    import inspect
    from elite.bin import dispatch_authorized_cycles
    src = inspect.getsource(dispatch_authorized_cycles)
    assert "catedralx-economic-cycle:" in src, \
        "El fallback determinista de idempotency_key desapareció"


def test_idempotency_key_propagated_as_header():
    """K1-DISP-IDEM: la clave se envía como header HTTP Idempotency-Key."""
    import inspect
    from elite.bin import dispatch_agents
    src = inspect.getsource(dispatch_agents)
    assert '"Idempotency-Key"' in src or "'Idempotency-Key'" in src, \
        "El header HTTP Idempotency-Key ya no se propaga"
