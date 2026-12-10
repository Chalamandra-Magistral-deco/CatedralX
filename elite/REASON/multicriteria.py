"""
Compatibilidad hacia atrás.
La implementación real ahora reside en MCX/multicriteria.py
"""
from MCX.multicriteria import (
    CathedralEvaluation,
    blocked_uncertainty,
    compute_evaluation_hash,
    verify_evaluation_hash,
    evaluation_policy,
)

__all__ = [
    "CathedralEvaluation",
    "blocked_uncertainty",
    "compute_evaluation_hash",
    "verify_evaluation_hash",
    "evaluation_policy",
]
