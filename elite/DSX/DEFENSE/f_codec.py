"""Cifrado Lingüístico (Idioma F / Defensa Lateral).

Transforma la telemetría y los logs en Idioma F (jerigonza: vocal -> v+f+v)
y los codifica en Base64. No es criptografía fuerte; es una capa de
ofuscación semántica para evadir análisis pasivo.
"""
from __future__ import annotations

import base64
import re

_VOWEL_RE = re.compile(r"([aeiouáéíóúAEIOUÁÉÍÓÚ])")
_DECODE_RE = re.compile(r"([aeiouáéíóú])f\1|([AEIOUÁÉÍÓÚ])F\2")


def _to_idioma_f(match: re.Match[str]) -> str:
    v = match.group(1)
    sep = "F" if v.isupper() else "f"
    return f"{v}{sep}{v}"


def _from_idioma_f(match: re.Match[str]) -> str:
    return match.group(1) or match.group(2)


def encode_text(value: str) -> str:
    """Aplica Idioma F (v -> vfv) y luego Base64."""
    if not isinstance(value, str):
        raise ValueError("El valor a cifrar debe ser un string.")
    ofuscado = _VOWEL_RE.sub(_to_idioma_f, value)
    return base64.b64encode(ofuscado.encode("utf-8")).decode("ascii")


def decode_text(value: str) -> str:
    """Revierte Base64 y luego el Idioma F (vfv -> v)."""
    if not isinstance(value, str):
        raise ValueError("El valor cifrado debe ser un string.")
    try:
        texto_ofuscado = base64.b64decode(value.encode("ascii"), validate=True).decode("utf-8")
    except Exception as exc:
        raise ValueError("Fallo al decodificar Base64.") from exc
    return _DECODE_RE.sub(_from_idioma_f, texto_ofuscado)
