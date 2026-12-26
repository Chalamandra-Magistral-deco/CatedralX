"""Consumidor del flujo venoso: aplica hormone_delta al hormonas.json.

Uso:
    PYTHONPATH=elite python3 -m bin.consume_venous <path/ledger.venous.jsonl>
"""
import json
import sys
from pathlib import Path

from OPTIMIZE.state_paths import canonical_state_path


def apply_venous(venous_path: Path) -> int:
    if not venous_path.exists():
        return 0
    state_path = canonical_state_path()
    state = json.loads(state_path.read_text()) if state_path.exists() else {"concentracion_actual": {}}
    conc = state.setdefault("concentracion_actual", {})
    applied = 0
    for line in venous_path.read_text().splitlines():
        if not line.strip():
            continue
        evt = json.loads(line)
        if evt.get("event_type") != "feedback":
            continue
        delta = (evt.get("payload") or {}).get("hormone_delta") or {}
        for k, v in delta.items():
            cur = float(conc.get(k, 0.5))
            conc[k] = max(0.0, min(1.0, cur + float(v)))
        applied += 1
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2))
    return applied


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("uso: consume_venous.py <path/to/.venous.jsonl>")
    n = apply_venous(Path(sys.argv[1]))
    print(f"aplicados: {n} eventos")
