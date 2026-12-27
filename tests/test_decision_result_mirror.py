"""Espejo builder <-> decision_result.json: formato, no valores."""
import json
from pathlib import Path
from elite.contracts import builder

def test_mirror_patterns():
    schema = json.loads(Path("elite/contracts/schemas/decision_result.json").read_text())
    props = schema["properties"]
    assert builder._TRACE_ID_RE.pattern == props["trace_id"]["pattern"] == r"^(?!0{32})[0-9a-f]{32}$"
    assert builder._EVALUATION_HASH_RE.pattern == props["evaluation_hash"]["pattern"] == r"^[0-9a-f]{64}$"
    assert builder._CONTRACT_HASH_RE.pattern == props["contract_hash"]["pattern"] == r"^[0-9a-f]{64}$"
    assert builder._TRACE_ID_RE.fullmatch("0" * 32) is None
    assert builder._EVALUATION_HASH_RE.fullmatch("0" * 64) is not None



def test_schema_rejects_undeclared_properties():
    schema = json.loads(Path("elite/contracts/schemas/decision_result.json").read_text())
    assert schema["additionalProperties"] is False
