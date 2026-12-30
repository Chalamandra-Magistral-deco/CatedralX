"""Flujo de 3 etapas del Pilar 2 (01-TARGETS -> 02-WORKSPACE -> 03-OUTPUT).

Preserva la invariante de CatedralX: los directorios de estado/pipeline
residen fuera del repositorio y la salida mantiene limites de no ejecucion.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

STAGE_TARGETS = "01-TARGETS"
STAGE_WORKSPACE = "02-WORKSPACE"
STAGE_OUTPUT = "03-OUTPUT"

REPO_ROOT = Path(__file__).resolve().parents[2]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _dumps_canonical(doc: Mapping[str, Any]) -> bytes:
    return json.dumps(
        doc, sort_keys=True, ensure_ascii=False, allow_nan=False
    ).encode("utf-8")


def _write_once(path: Path, data: bytes) -> None:
    try:
        with path.open("xb") as fh:
            fh.write(data)
    except FileExistsError:
        if path.read_bytes() != data:
            raise FileExistsError(
                f"Artefacto Pilar 2 write-once ya existe con contenido distinto: {path}"
            ) from None


def _validate_external_root(root: Path) -> Path:
    resolved = root.expanduser().resolve()
    try:
        resolved.relative_to(REPO_ROOT)
    except ValueError:
        return resolved
    raise ValueError(f"La raíz del pipeline Pilar 2 debe estar fuera del repositorio: {resolved}")


def ensure_pilar2_dirs(root: Path) -> dict[str, Path]:
    """Valida que root sea externo al repo y crea 01-TARGETS, 02-WORKSPACE y 03-OUTPUT."""
    base = _validate_external_root(root)
    paths = {
        STAGE_TARGETS: base / STAGE_TARGETS,
        STAGE_WORKSPACE: base / STAGE_WORKSPACE,
        STAGE_OUTPUT: base / STAGE_OUTPUT,
    }
    for stage_path in paths.values():
        stage_path.mkdir(parents=True, exist_ok=True)
    return paths


def run_pilar2_pipeline(
    target_id: str,
    payload: Mapping[str, Any],
    root: Path,
    processor: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Ejecuta 01-TARGETS -> 02-WORKSPACE -> 03-OUTPUT con hashes SHA-256."""
    if not target_id or "/" in target_id or "\\" in target_id or ".." in target_id:
        raise ValueError(f"target_id inválido: {target_id!r}")

    dirs = ensure_pilar2_dirs(root)

    # 1. 01-TARGETS (entrada inmutable)
    target_doc = {"target_id": target_id, "payload": dict(payload)}
    target_bytes = _dumps_canonical(target_doc)
    target_hash = _sha256_bytes(target_bytes)
    target_path = dirs[STAGE_TARGETS] / f"{target_id}.json"
    _write_once(target_path, target_bytes)

    # 2. 02-WORKSPACE (evaluación aislada)
    work_result = processor(target_doc) if processor is not None else {"status": "PASSTHROUGH", "data": dict(payload)}
    workspace_doc = {
        "target_id": target_id,
        "target_sha256": target_hash,
        "workspace_result": work_result,
    }
    workspace_bytes = _dumps_canonical(workspace_doc)
    workspace_hash = _sha256_bytes(workspace_bytes)
    workspace_path = dirs[STAGE_WORKSPACE] / f"{target_id}.json"
    _write_once(workspace_path, workspace_bytes)

    # 3. 03-OUTPUT (salida fail-closed)
    output_doc = {
        "target_id": target_id,
        "target_sha256": target_hash,
        "workspace_sha256": workspace_hash,
        "result": work_result,
        "analysis_only": True,
        "orders_created": False,
        "orders_executed": False,
        "authorization": "NOT_GRANTED",
        "independent_acceptance_required": True,
    }
    output_bytes = _dumps_canonical(output_doc)
    output_hash = _sha256_bytes(output_bytes)
    output_path = dirs[STAGE_OUTPUT] / f"{target_id}.json"
    _write_once(output_path, output_bytes)

    return {
        "target_id": target_id,
        "paths": {
            STAGE_TARGETS: str(target_path),
            STAGE_WORKSPACE: str(workspace_path),
            STAGE_OUTPUT: str(output_path),
        },
        "hashes": {
            STAGE_TARGETS: target_hash,
            STAGE_WORKSPACE: workspace_hash,
            STAGE_OUTPUT: output_hash,
        },
        "output": output_doc,
    }
