"""Flujo Vital (Circulación / Bombeo de Oxígeno).

Escribe el snapshot (oxígeno) de forma atómica y lo firma criptográficamente.
Es el encargado de transportar la sangre (datos) desde el entorno hasta el
Altar Central (REASON) sin corrupción.
"""
from __future__ import annotations

import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Any

from .sensors import normalize_market_payload
from .snapshot_signing import sign_snapshot_payload, snapshots_require_signature

logger = logging.getLogger(__name__)


def snapshot_path() -> Path:
    env_path = os.environ.get("CATEDRALX_SNAPSHOT_PATH")
    if env_path:
        return Path(env_path).expanduser()
    # Preferencia por memoria compartida si existe (Linux/Docker)
    default_shm = Path("/dev/shm/cathedral_snapshot.json")  # nosec B108  # shm intencional con fallback; escrito atómicamente + chmod 0600
    if default_shm.parent.exists():
        return default_shm
    # Fallback para entornos sin /dev/shm (Termux, macOS, etc.)
    return Path.home() / ".local" / "state" / "chalamandra" / "catedralx" / "cathedral_snapshot.json"


def write_observation(payload: dict[str, Any], path: str | Path | None = None) -> Path:
    data = normalize_market_payload(payload)
    target = Path(path).expanduser() if path else snapshot_path()
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    envelope: dict[str, Any] = {"PERCEIVE": data}
    if snapshots_require_signature():
        # A missing or invalid signing key is a hard failure in the canonical path.
        # Unsigned output is permitted only when isolated tests explicitly opt in.
        envelope = sign_snapshot_payload(envelope)

    fd, temporary_name = tempfile.mkstemp(
        prefix=target.name + ".", dir=str(target.parent), text=True
    )
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(envelope, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, target)
        directory_flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
        directory_fd = os.open(str(target.parent), directory_flags)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except Exception:
        try:
            os.close(fd)
        except OSError:
            logger.debug("optional path unavailable", exc_info=True)
        try:
            os.unlink(temporary_name)
        except OSError:
            logger.debug("optional path unavailable", exc_info=True)
        raise
    return target
