"""Regression tests for the executable DecisionResult contract."""
import pytest

from elite.contracts.builder import canonical_decision_result_hash
from elite.contracts.result_store import _validate_decision_result


def _valid_record():
    evaluation_hash = "a" * 64
    record = {
        "result_id": "result-001",
        "status": "UNCERTAIN",
        "engine": "CatedralX",
        "decision": "hold",
        "evaluation_hash": evaluation_hash,
        "evaluation_gate": "BLOCKED_EVIDENCE",
        "cycle_id": None,
        "evidence": [],
        "assumptions": [],
        "risks": [],
        "provenance": [],
        "trace_id": "1" * 32,
        "analysis_only": True,
        "orders_created": False,
        "orders_executed": False,
        "evaluation": {"evaluation_hash": evaluation_hash},
    }
    record["contract_hash"] = canonical_decision_result_hash(record)
    return record


def test_result_store_requires_evaluation():
    record = _valid_record()
    del record["evaluation"]
    record["contract_hash"] = canonical_decision_result_hash(record)
    with pytest.raises(ValueError, match="faltan evaluation"):
        _validate_decision_result(record)


def test_result_store_requires_evaluation_hash_inside_evaluation():
    record = _valid_record()
    record["evaluation"] = {}
    record["contract_hash"] = canonical_decision_result_hash(record)
    with pytest.raises(ValueError, match="evaluation.evaluation_hash"):
        _validate_decision_result(record)


def test_result_store_requires_matching_evaluation_hashes():
    record = _valid_record()
    record["evaluation"]["evaluation_hash"] = "b" * 64
    record["contract_hash"] = canonical_decision_result_hash(record)
    with pytest.raises(ValueError, match="debe coincidir"):
        _validate_decision_result(record)


def test_result_store_accepts_schema_conformant_evaluation():
    _validate_decision_result(_valid_record())
