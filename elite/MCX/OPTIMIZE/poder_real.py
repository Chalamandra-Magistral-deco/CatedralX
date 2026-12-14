"""Poder Real (Conversión de Valor y Metabolismo).

Mide la capacidad de compra real del capital (ej. ratio BTC/Oro). 
Representa la energía metabólica disponible a largo plazo, ajustando el
valor nominal por el poder adquisitivo real.
"""
import math


def ratio_btc_oro(precio_btc: float, precio_oro: float) -> dict:
    btc, oro = float(precio_btc), float(precio_oro)
    if not all(math.isfinite(x) and x > 0 for x in (btc, oro)):
        raise ValueError("both observed prices must be positive and finite")
    return {"ratio": round(btc / oro, 8), "btc_price": btc, "gold_price": oro,
            "source": "caller_supplied", "analysis_only": True}
