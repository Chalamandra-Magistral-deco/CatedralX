#!/usr/bin/env python3
"""Ejecuta las suites de evidencia sobre HEAD y deja logs + manifiesto + SHA256SUMS.

Fail-closed: exige arbol limpio antes y despues, no sobrescribe un directorio
existente y devuelve codigo != 0 si cualquier suite falla. No interpreta nada:
solo registra lo que pytest imprimio.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = "catedralx-test-run-manifest/v3"

SUITE_A = [
    "tests/test_dsx_mcx_contracts.py", "tests/test_acceptance_contract.py",
    "tests/test_action_contract.py", "tests/test_cathedral_vectors.py",
    "tests/test_user_feedback.py", "tests/test_mcx_ganancias.py",
    "tests/test_chalamandra_master_cycle.py",
]
SUITE_B = [
    "tests/test_hormonal_state_integrity.py", "tests/test_dispatch_agents.py",
    "tests/test_dispatch_authorized_cycles.py", "tests/test_sustainability_governance.py",
    "tests/test_chalamandra_master_cycle.py", "tests/test_order_safety.py",
    "tests/test_trace_propagation.py", "tests/test_runtime_boundary_evidence.py",
]
VALIDATION = [
    "tests/test_acceptance_contract.py", "tests/test_order_safety.py",
    "tests/test_dsx_mcx_contracts.py", "tests/test_resource_monitor.py",
    "tests/test_sustainability_governance.py", "tests/test_user_feedback.py",
    "tests/test_economic_cycle.py", "tests/test_hormonal_state_integrity.py",
    "tests/test_cathedral_vectors.py", "tests/test_action_contract.py",
    "tests/test_mcx_ganancias.py", "tests/test_cognitive_state.py",
    "tests/test_dispatch_agents.py", "tests/test_trace_propagation.py",
]
SUITES = [("A", SUITE_A), ("B", SUITE_B), ("VALIDATION", VALIDATION), ("FULL", [])]


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def dirty(exclude: str | None = None) -> list[str]:
    lines = git("status", "--porcelain", "--untracked-files=all").splitlines()
    if exclude:
        lines = [l for l in lines if not l[3:].startswith(exclude)]
    return lines


def counts(text: str) -> dict:
    out = {
        "passed": 0, "failed": 0, "skipped": 0, "errors": 0,
        "summary_found": False,
    }
    pattern = r"(\d+) (passed|failed|skipped|errors?)\b"

    for line in reversed(text.splitlines()):
        matches = re.findall(pattern, line)
        if matches:
            for n, word in matches:
                key = "errors" if word.startswith("error") else word
                out[key] = int(n)
            out["summary_found"] = True
            break

    return out


def main() -> int:
    head = git("rev-parse", "HEAD")
    branch = git("rev-parse", "--abbrev-ref", "HEAD")
    out = ROOT / "docs" / "audit" / "evidence" / f"test_runs_{head[:7]}"
    rel_out = out.relative_to(ROOT).as_posix() + "/"
    if out.exists():
        print(f"ABORT: ya existe {rel_out}")
        return 2
    if dirty():
        print("ABORT: arbol de trabajo no limpio:")
        print("\n".join(dirty()))
        return 2
    out.mkdir(parents=True)
    runs, failed = [], False
    for name, files in SUITES:
        cmd = [sys.executable, "-m", "pytest", "-q", *files]
        t0, started = time.monotonic(), now()
        try:
            proc = subprocess.run(cmd, cwd=ROOT, capture_output=True)
            return_code = proc.returncode
            log = proc.stdout + proc.stderr
        except OSError as exc:
            return_code = 127
            log = f"ERROR al iniciar pytest: {exc}\n".encode("utf-8")

        finished, wall = now(), round(time.monotonic() - t0, 3)
        (out / f"{name}.log").write_bytes(log)
        c = counts(log.decode("utf-8", errors="replace"))
        ok = (
            return_code == 0
            and c["summary_found"]
            and c["passed"] > 0
            and c["failed"] == 0
            and c["errors"] == 0
        )
        failed |= not ok
        runs.append({
            "suite": name, "command": cmd, "files": files,
            "exit_code": return_code, **c,
            "started_at_utc": started, "finished_at_utc": finished, "wall_seconds": wall,
            "log_file": f"{name}.log", "log_sha256": sha256(log),
        })
        print(f"{name:11} exit={return_code} {c}")
    after = dirty(exclude=rel_out)
    manifest = {
        "schema": SCHEMA, "repository": ROOT.name, "head": head, "branch": branch,
        "python": sys.version.split()[0],
        "working_tree_clean_before": True,
        "working_tree_clean_after_excluding_output": not after,
        "evidence_output_created": out.exists(),
        "created_at_utc": now(), "runs": runs,
        "scope": {"local_execution": True, "production_certification": False,
                  "runtime_invariants_closed": False},
    }
    mbytes = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    (out / "test_run_manifest.json").write_bytes(mbytes)
    sums = [f"{r['log_sha256']}  {r['log_file']}" for r in runs]
    sums.append(f"{sha256(mbytes)}  test_run_manifest.json")
    (out / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    if after:
        print("FALLO: los tests modificaron el arbol:\n" + "\n".join(after))
    print(f"EVIDENCIA en {rel_out} (head {head[:7]})")
    return 1 if (failed or after) else 0


if __name__ == "__main__":
    sys.exit(main())
