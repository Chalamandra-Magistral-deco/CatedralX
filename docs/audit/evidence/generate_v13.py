#!/usr/bin/env python3
import json
import hashlib
from pathlib import Path

ROOT = Path("/data/data/com.termux/files/home/chalamandra/repos/CatedralX")
V12_PATH = ROOT / "docs/audit/invariant_traceability_v1_2.json"
V13_PATH = ROOT / "docs/audit/invariant_traceability_v1_3.json"

EVALUATED_HEAD = "1b8b4cfda4ded26e92312fe2777bd4debf64c52f"
GENERATION_BRANCH = "audit/graph-certification-evidence-20261222"

v12_bytes = V12_PATH.read_bytes()
v12_sha = hashlib.sha256(v12_bytes).hexdigest()
v12 = json.loads(v12_bytes)

v13 = json.loads(json.dumps(v12))  # deep copy

m = v13["meta"]
m["document"] = "invariant_traceability_matrix_v1.3"
m["version"] = "1.3"
m["evaluated_head"] = EVALUATED_HEAD
m["generation_branch"] = GENERATION_BRANCH
m["source_artifact"] = "docs/audit/invariant_traceability_v1_2.json"
m["source_sha256"] = v12_sha
m["source_meta_v1_2"] = v12["meta"]

suite_c = {
    "suite": "C",
    "head": EVALUATED_HEAD,
    "passed": 28,
    "exit_code": 0,
    "files": [
        "tests/test_dispatch_agents.py",
        "tests/test_dispatch_authorized_cycles.py",
    ],
    "scope": "k1_disp_idem_idempotency_key_validation_and_existing_regression",
    "new_tests_added": 10,
}
m.setdefault("test_evidence", []).append(suite_c)

new_inv = {
    "control_point": {
        "file": "elite/bin/dispatch_agents.py",
        "lines": "161-175",
        "snippet_sha": "9d10e4d1d0e2",
        "snippet_sha256": "9d10e4d1d0e284444a576efd3b4ab06f66abe3c60c73a289cd4c115bc80b3278",
    },
    "declaration": "Idempotency-Key en dispatch_task() debe ser 8-128 chars, sin CR ni LF ni espacios vacíos; dispatch_authorized_cycles usa fallback determinista 'catedralx-economic-cycle:<cycle_id>' cuando falta",
    "domain": "DISPATCH",
    "evidence": {
        "type": "static_anchor_search",
        "method": "Regex anchor search at evaluated HEAD with full SHA-256 snippet hashes",
        "result": "6 anchor(s) found: validation 8-128 chars, no CR, no LF, fallback determinista, header propagation",
    },
    "id": "K1-DISP-IDEM",
    "notes": "G^T: snippet crítico sin invariante hasta v1.3. Test negativo añadido en commit 1b8b4cf (5 rechazos + 3 positivos + 2 de fuente). Pendiente: test de integración E2E contra el API real y validación 226.",
    "runtime_status": "PENDIENTE_RUNTIME",
    "static_status": "VERIFICADO_ESTÁTICAMENTE",
    "test_status": "PASADO_SUITE_C",
    "validation_status": "PENDIENTE_VALIDATION_226",
}
v13["invariants"].append(new_inv)

s = v13["summary"]
s["total_invariants"] = 18
s["by_domain"]["DISPATCH"] = s["by_domain"].get("DISPATCH", 0) + 1
s["by_static_status"]["VERIFICADO_ESTÁTICAMENTE"] = (
    s["by_static_status"].get("VERIFICADO_ESTÁTICAMENTE", 0) + 1
)
s["by_test_status"]["PASADO_SUITE_C"] = (
    s["by_test_status"].get("PASADO_SUITE_C", 0) + 1
)
s["by_validation_status"]["PENDIENTE_VALIDATION_226"] = (
    s["by_validation_status"].get("PENDIENTE_VALIDATION_226", 0) + 1
)
s["by_runtime_status"]["PENDIENTE_RUNTIME"] = (
    s["by_runtime_status"].get("PENDIENTE_RUNTIME", 0) + 1
)

v13_json = json.dumps(v13, indent=2, ensure_ascii=False, sort_keys=True)
V13_PATH.write_text(v13_json, encoding="utf-8")
v13_sha = hashlib.sha256(v13_json.encode("utf-8")).hexdigest()

print(f"v1.3 written: {V13_PATH}")
print(f"v1.3 size: {len(v13_json.encode('utf-8'))} bytes")
print(f"v1.3 SHA-256: {v13_sha}")
print(f"v1.2 SHA-256: {v12_sha}")
print()
print("=== summary ===")
print(f"total_invariants: {s['total_invariants']}")
print(f"by_domain: {json.dumps(s['by_domain'], sort_keys=True)}")
print(f"by_static_status: {json.dumps(s['by_static_status'], sort_keys=True)}")
print(f"by_test_status: {json.dumps(s['by_test_status'], sort_keys=True)}")
print(f"by_validation_status: {json.dumps(s['by_validation_status'], sort_keys=True)}")
print(f"by_runtime_status: {json.dumps(s['by_runtime_status'], sort_keys=True)}")
