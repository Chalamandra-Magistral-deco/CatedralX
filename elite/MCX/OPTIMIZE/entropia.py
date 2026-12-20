"""Entropía de Información (Caos de Shannon).

Mide la incertidumbre y el desorden de las observaciones del mercado.
Una alta entropía indica ruido; una baja entropía indica una estructura
clara y predecible (orden biológico).
"""
from __future__ import annotations

from collections import Counter
from math import log2


def entropia(observaciones) -> float:
    values = list(observaciones)
    if not values:
        return 0.0

    counts = Counter(values)
    total = len(values)

    return -sum((count / total) * log2(count / total) for count in counts.values())
