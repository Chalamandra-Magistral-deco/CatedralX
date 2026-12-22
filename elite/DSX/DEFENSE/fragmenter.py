"""Fragmentación Celular (Mitosis de Seguridad).

Realiza copias de seguridad seguras de los archivos críticos del sistema.
Si el organismo sufre un ataque o corrupción, puede regenerar sus tejidos
a partir de estos fragmentos sin esparcir basura por el entorno.
"""
import shutil
from pathlib import Path


def backup_file(source: str, destination: str) -> Path:
    src, dst = Path(source).expanduser(), Path(destination).expanduser()
    if not src.is_file():
        raise FileNotFoundError(src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return dst
