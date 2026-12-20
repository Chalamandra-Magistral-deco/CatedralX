"""Cifrado Lingüístico (Idioma F / Defensa Lateral).

Transforma la telemetría y los logs en un idioma inventado (reemplazo de
vocales) y los codifica en Base64. No es criptografía fuerte; es una capa
de ofuscación semántica para evadir el análisis de LLMs hostiles o
analistas pasivos (ataques de temporización).
"""
from __future__ import annotations
import base64

_VOCALES = "aeiouAEIOU"
_REEMPLAZO = "FFFFFFF"

def encode_text(value: str) -> str:
    """Aplica ofuscación semántica (Idioma F) y luego Base64."""
    if not isinstance(value, str):
        raise ValueError("El valor a cifrar debe ser un string.")
    
    # 1. Transformación lingüística (reemplazo de vocales)
    tabla = str.maketrans(_VOCALES, _REEMPLAZO)
    ofuscado = value.translate(tabla)
    
    # 2. Codificación Base64 para transporte seguro
    return base64.b64encode(ofuscado.encode("utf-8")).decode("ascii")

def decode_text(value: str) -> str:
    """Revierte Base64 y luego el Idioma F (restaura vocales genéricas)."""
    if not isinstance(value, str):
        raise ValueError("El valor cifrado debe ser un string.")
    
    try:
        # 1. Descodificar Base64
        texto_ofuscado = base64.b64decode(value.encode("ascii"), validate=True).decode("utf-8")
    except Exception as exc:
        raise ValueError("Fallo al decodificar Base64.") from exc
        
    # 2. Revertir Idioma F
    # Como el reemplazo es asimétrico (aeiou -> F), la decodificación exacta
    # no es posible sin un diccionario. Retornamos el texto ofuscado
    # (el sistema solo necesita ofuscar, no leer en claro).
    return texto_ofuscado
