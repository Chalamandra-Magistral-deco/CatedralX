"""Integración: Secreción hormonal + snapshot + veto BDNF + flujo arterial."""
import json
import pytest


def test_snapshot_hormonas_escribe_archivo(tmp_path, monkeypatch):
    monkeypatch.setenv("CATEDRALX_STATE_PATH", str(tmp_path / "h.json"))
    from OPTIMIZE.state_paths import snapshot_hormonas
    path = snapshot_hormonas(
        {"dopamina_D": 0.7, "gaba_G": 0.3},
        tag="test",
        extra={"ejecucion_permitida": True},
    )
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    assert data["tag"] == "test"
    assert data["hormonas"]["dopamina_D"] == 0.7
    assert data["extra"]["ejecucion_permitida"] is True


def test_dispatch_with_hormones_default():
    """attach_hormones=True por defecto inyecta hormones."""
    from bin.dispatch_agents import dispatch_task
    import json
    captured = {}
    def fake_urlopen(req, timeout):
        captured["body"] = json.loads(req.data.decode("utf-8"))
        class FakeResp:
            status = 202
            def read(self, n=None): return b'{"status":"queued"}'
            def __enter__(self): return self
            def __exit__(self, *a): pass
        return FakeResp()
    import bin.dispatch_agents as da
    da.urlopen = fake_urlopen
    try:
        dispatch_task("test", {"foo": 1}, "http://127.0.0.1:8766", "x" * 32, timeout=1)
    except Exception:
        pass
    assert "hormones" in captured["body"]["payload"]
    assert "concentracion" in captured["body"]["payload"]["hormones"]
