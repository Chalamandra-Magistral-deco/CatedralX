"""Housekeeping: rotación de logs append-only. Elimina residuos del sistema."""
from __future__ import annotations

import time

import gzip
import os
import shutil
from pathlib import Path


def rotate_jsonl(
    path: Path | str,
    max_size_bytes: int = 50 * 1024 * 1024,  # 50 MB
    max_age_days: int = 30,
    compress: bool = True,
) -> dict:
    """Rota un JSONL: si supera tamaño o antigüedad, lo archiva y comprime.
    
    Retorna {rotated, archived_path, new_size, reason}.
    """
    target = Path(path).expanduser().resolve()
    if not target.exists():
        return {"rotated": False, "reason": "not_found", "path": str(target)}

    size = target.stat().st_size
    age_days = (time.time() - target.stat().st_mtime) / 86400

    if size < max_size_bytes and age_days < max_age_days:
        return {"rotated": False, "reason": "under_threshold",
                "size": size, "age_days": age_days}

    # Archivar: renombrar con timestamp y comprimir
    timestamp = int(time.time())
    archived = target.with_name(f"{target.stem}.{timestamp}.jsonl")
    shutil.move(str(target), str(archived))

    if compress:
        with open(archived, "rb") as src, gzip.open(f"{archived}.gz", "wb") as dst:
            shutil.copyfileobj(src, dst)
        archived.unlink()

    return {
        "rotated": True,
        "reason": "size" if size >= max_size_bytes else "age",
        "archived_path": f"{archived}.gz" if compress else str(archived),
        "previous_size": size,
        "previous_age_days": age_days,
    }


def prune_archives(
    directory: Path | str,
    max_age_days: int = 90,
) -> dict:
    """Elimina archivos .gz más antiguos que max_age_days. Última línea de defensa."""
    target = Path(directory).expanduser().resolve()
    if not target.is_dir():
        return {"deleted": [], "reason": "not_a_directory"}

    now = time.time()
    deleted = []
    for archive in target.glob("*.jsonl.gz"):
        age_days = (now - archive.stat().st_mtime) / 86400
        if age_days > max_age_days:
            archive.unlink()
            deleted.append(str(archive))

    return {"deleted": deleted, "count": len(deleted)}


# ---------------------------------------------------------------------
# MELATONINA: Consolidación nocturna y limpieza de residuos
# ---------------------------------------------------------------------
def secrecion_melatonina(log_path: Path | str, cache_dir: Path | str) -> dict:
    """
    Ejecuta la limpieza de residuos del organismo.
    Basado en el blueprint de Homeostasis (Melatonina).
    """
    rotacion = rotate_jsonl(log_path, max_size_bytes=10 * 1024 * 1024, max_age_days=15)
    limpieza = prune_archives(cache_dir, max_age_days=30)
    
    return {
        "estado": "SUEÑO_REPARADOR",
        "log_rotado": rotacion,
        "basura_eliminada": limpieza["count"]
    }
