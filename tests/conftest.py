import sys
from pathlib import Path
import pytest

_ELITE = Path(__file__).resolve().parent.parent / "elite"
if str(_ELITE) not in sys.path:
    sys.path.insert(0, str(_ELITE))


@pytest.fixture(autouse=True)
def _isolate_catedralx_state(monkeypatch, tmp_path):
    """Aísla el estado persistente por test: evita contaminación entre órdenes."""
    monkeypatch.setenv("CATEDRALX_STATE_PATH", str(tmp_path / "hormonas.json"))
    monkeypatch.setenv("CATEDRALX_IMPACT_LEDGER_PATH", str(tmp_path / "ledger.jsonl"))
    monkeypatch.setenv("CATEDRALX_DSX_AUTH_SECRET", "x" * 32)
    # Limpia cachés si existen
    try:
        from OPTIMIZE import state_paths as _sp
        for attr in dir(_sp):
            if "cache" in attr.lower() or "_cached" in attr.lower():
                try:
                    setattr(_sp, attr, None)
                except Exception:
                    pass
    except Exception:
        pass
    yield
