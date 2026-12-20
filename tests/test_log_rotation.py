"""Tests para log_rotation.py — housekeeping del corazón biomimético."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import gzip
import json
import time
import pytest
from elite.REASON.log_rotation import rotate_jsonl, prune_archives


def test_no_rota_si_bajo_umbral(tmp_path):
    log = tmp_path / "test.jsonl"
    log.write_text('{"a":1}\n')
    result = rotate_jsonl(log, max_size_bytes=10_000_000)
    assert result["rotated"] is False
    assert result["reason"] == "under_threshold"
    assert log.exists()


def test_rota_si_supera_tamano(tmp_path):
    log = tmp_path / "test.jsonl"
    log.write_text("x" * 1_000_000)
    result = rotate_jsonl(log, max_size_bytes=500_000, compress=True)
    assert result["rotated"] is True
    assert result["reason"] == "size"
    assert not log.exists()
    assert Path(result["archived_path"]).exists()
    assert result["archived_path"].endswith(".gz")


def test_archivo_comprimido_es_legible(tmp_path):
    log = tmp_path / "test.jsonl"
    content = '{"test":1}\n' * 1000
    log.write_text(content)
    result = rotate_jsonl(log, max_size_bytes=1000, compress=True)
    with gzip.open(result["archived_path"], "rt") as f:
        assert f.read() == content


def test_prune_elimina_archivos_viejos(tmp_path):
    # Crear archivo gz con mtime antiguo
    old = tmp_path / "old.jsonl.gz"
    old.write_bytes(b"")
    old_time = time.time() - (100 * 86400)
    import os
    os.utime(old, (old_time, old_time))

    # Crear archivo reciente
    recent = tmp_path / "recent.jsonl.gz"
    recent.write_bytes(b"")

    result = prune_archives(tmp_path, max_age_days=90)
    assert old.as_posix() in result["deleted"]
    assert not old.exists()
    assert recent.exists()
