"""Rutas de Estado (Aislamiento del Estado Endócrino).

Define la ubicación de hormonas.json. El archivo debe vivir fuera del
repositorio de código para proteger la soberanía del estado químico
frente a modificaciones accidentales.
"""
from __future__ import annotations

import os
from pathlib import Path


def canonical_state_path() -> Path:
    """Return the single configured state path, outside the repository."""
    configured = os.environ.get("CATEDRALX_STATE_PATH")
    candidate = (
        Path(configured).expanduser()
        if configured
        else (
            Path.home()
            / ".local"
            / "state"
            / "chalamandra"
            / "catedralx"
            / "hormonas.json"
        )
    )
    resolved = candidate.resolve()
    repo_root = Path(__file__).resolve().parents[2]
    if resolved == repo_root or repo_root in resolved.parents:
        raise ValueError(
            "CATEDRALX_STATE_PATH debe estar fuera del repositorio de CatedralX."
        )
    return resolved


# =====================================================================
# El Sagrario: snapshot de estado hormonal tras cada ciclo
# =====================================================================
def snapshot_hormonas(hormonas: dict, *, tag: str = "auto", extra: dict | None = None) -> str:
    """Persiste un snapshot del estado hormonal en MSX/snapshots/.

    Uso desde orchestrator al final del ciclo:
        snapshot_hormonas(estado_quimico, tag=cycle_id)
    Devuelve la ruta del archivo escrito.
    """
    import json as _json
    import time as _time
    from pathlib import Path as _Path

    snap_dir = _Path(__file__).resolve().parent.parent / "MSX" / "snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    now = _time.time()
    snap = {
        "ts": now,
        "tag": str(tag),
        "hormonas": dict(hormonas or {}),
        "extra": dict(extra or {}),
    }
    path = snap_dir / f"snap_{int(now)}_{tag}.json"
    path.write_text(_json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(path)
