#!/usr/bin/env python3
import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
V13_PATH = ROOT / "docs/audit/invariant_traceability_v1_3.json"
V14_PATH = ROOT / "docs/audit/invariant_traceability_v1_4.json"
EVIDENCE_DIR = ROOT / "docs/audit/evidence/runtime_20261224"

def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()

def sha256_file(path):
    return sha256_bytes(path.read_bytes())

v13_bytes = V13_PATH.read_bytes()
v13 = json.loads(v13_bytes)
v14 = json.loads(json.dumps(v13))

head = git("rev-parse", "HEAD")
branch = git("branch", "--show-current")
dirty = git("status", "--porcelain").splitlines() if git("status", "--porcelain") else []

meta = v14["meta"]
meta["document"] = "invariant_traceability_matrix_v1.4"
meta["version"] = "1.4"
meta["static_anchor_head"] = v13["meta"].get("evaluated_head")
meta["evaluated_head"] = head
meta["generation_branch"] = branch
meta["source_artifact"] = "docs/audit/invariant_traceability_v1_3.json"
meta["source_sha256"] = sha256_bytes(v13_bytes)
meta["source_meta_v1_3"] = v13["meta"]
meta["artifact_commit"] = None
meta["working_tree_dirty"] = bool(dirty)
meta["working_tree_porcelain_entries"] = len(dirty)

runtime_files = [
    EVIDENCE_DIR / "vector_96a15fe5.json",
    EVIDENCE_DIR / "vector_5588ad16.json",
    EVIDENCE_DIR / "numeros_latest.txt",
    EVIDENCE_DIR / "ciclo_33028d21.txt",
    EVIDENCE_DIR / "numeros_de40ca7d.txt",
    EVIDENCE_DIR / "pytest_full.txt",
]
meta["runtime_evidence"] = [
    {
        "path": str(path.relative_to(ROOT)),
        "sha256": sha256_file(path),
    }
    for path in runtime_files
    if path.exists()
]

pytest_path = EVIDENCE_DIR / "pytest_full.txt"
if pytest_path.exists():
    text = pytest_path.read_text(encoding="utf-8", errors="replace")
    passed_match = re.search(r"(\d+) passed", text)
    failed_match = re.search(r"(\d+) failed", text)
    skipped_match = re.search(r"(\d+) skipped", text)
    failed = int(failed_match.group(1)) if failed_match else 0
    suite_d = {
        "suite": "D",
        "head": head,
        "passed": int(passed_match.group(1)) if passed_match else None,
        "failed": failed,
        "skipped": int(skipped_match.group(1)) if skipped_match else 0,
        "result": "failed" if failed else "passed",
        "working_tree_dirty": bool(dirty),
        "working_tree_porcelain_entries": len(dirty),
        "command": "PYTHONPATH=elite python -m pytest -q tests/",
        "evidence_path": str(pytest_path.relative_to(ROOT)),
        "evidence_sha256": sha256_file(pytest_path),
        "scope": "full_suite_at_runtime_head_dirty_tree",
    }
    evidence = meta.setdefault("test_evidence", [])
    if not any(item.get("suite") == "D" and item.get("head") == head for item in evidence):
        evidence.append(suite_d)

transitions = {
    "K1-REASON-GATES": (
        "Runtime parcial observado: inhibición neural, guard cognitivo DSX, "
        "guard final por gobernanza no verificada y handoff hold tamaño cero. "
        "No se observaron en vivo pánico activo, protección hamiltoniana ni firma DSX válida."
    ),
    "K1-DSX-AUTH": (
        "Runtime parcial observado: autorización final bloqueada, sin payload firmado válido "
        "y sin autorización de ejecución financiera. No se observó en vivo el camino de autorización firmada exitosa."
    ),
}

for inv in v14["invariants"]:
    inv.setdefault("anchor_set", [])
    inv.setdefault("test_refs", [])
    inv.setdefault("partial_reason", None)
    inv.setdefault("source_evidence_v1_1", None)
    inv.setdefault("runtime_evidence", [])
    if inv.get("anchor_set"):
        inv["provenance_status"] = "ANCLADO_EN_STATIC_ANCHOR_HEAD"
    else:
        inv.setdefault("provenance_status", "ANCLADO_EN_STATIC_ANCHOR_HEAD")

    note = transitions.get(inv["id"])
    if note:
        inv["runtime_status"] = "PARCIAL_RUNTIME"
        marker = "[v1.4 runtime]"
        current_notes = inv.get("notes") or ""
        if marker not in current_notes:
            inv["notes"] = (current_notes + " " if current_notes else "") + marker + " " + note
        record = {
            "primary_evidence_file": "docs/audit/evidence/runtime_20261224/numeros_latest.txt",
            "primary_cycle_id": "27a27e57-c818-44b8-acf4-58b70ff0f8e8",
            "supplementary_cycle_ids": [
                "33028d21-2f92-4ba4-bb56-d51c5bf278c7",
                "96a15fe5-04ca-4e18-855f-66116885a91b",
                "5588ad16-8c5e-45e3-9a8d-4be0705c379c",
                "de40ca7d-0b1a-4ffb-81cd-6ad33db6734c",
            ],
            "head": head,
            "evidence_dir": str(EVIDENCE_DIR.relative_to(ROOT)),
            "status": "partial_observed_blocked_path",
        }
        if not any(item.get("primary_cycle_id") == record["primary_cycle_id"] for item in inv["runtime_evidence"]):
            inv["runtime_evidence"].append(record)

summary = v14.setdefault("summary", {})
summary["total_invariants"] = len(v14["invariants"])
for field, key in [
    ("domain", "by_domain"),
    ("static_status", "by_static_status"),
    ("test_status", "by_test_status"),
    ("validation_status", "by_validation_status"),
    ("runtime_status", "by_runtime_status"),
]:
    summary[key] = dict(sorted(Counter(str(inv.get(field)) for inv in v14["invariants"]).items()))

v14_json = json.dumps(v14, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
V14_PATH.write_text(v14_json, encoding="utf-8")

print(f"v1.4 written: {V14_PATH}")
print(f"v1.4 SHA-256: {sha256_bytes(v14_json.encode('utf-8'))}")
print(f"v1.3 SHA-256: {sha256_bytes(v13_bytes)}")
print(json.dumps(summary, indent=2, sort_keys=True, ensure_ascii=False))
