"""Histéresis Sináptica (Filtro de Ruido).

Aplica una banda muerta a las decisiones. Si la señal es débil, mantiene
la decisión anterior. Evita que la neurona motora dispare compulsivamente
ante el ruido del mercado (chattering).
"""


def decision_con_histeresis(
    score_actual: float,
    decision_anterior: str,
    umbral: float = 0.2,
) -> str:
    """Keep the previous decision inside the hysteresis band."""
    if abs(score_actual) < umbral:
        return decision_anterior
    if score_actual > umbral:
        return "buy"
    if score_actual < -umbral:
        return "sell"
    return "hold"
