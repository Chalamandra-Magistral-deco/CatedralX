"""Fail-closed validation of pytest evidence for invariant traceability."""
from __future__ import annotations

import ast
import hashlib
import json
import re
from pathlib import Path


EXPECTED_RUNS = {"A", "B", "VALIDATION_226"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def test_names(path: Path) -> set[str]:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    found: set[str] = set()

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test_"):
                found.add(node.name)
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            if any(
                isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))
                and item.name == "__init__"
                for item in node.body
            ):
                continue
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_"):
                    found.add(f"{node.name}::{item.name}")

    return found


def load_test_evidence(
    root: Path,
    head: str,
    expected_runs: dict[str, list[str]],
    test_refs: list[str],
):
    manifest_path = root / "docs/audit/evidence/test_runs/test_run_manifest.json"

    if not manifest_path.is_file():
        raise SystemExit(f"MANIFEST_MISSING {manifest_path}")

    if set(expected_runs) != EXPECTED_RUNS:
        raise SystemExit("EXPECTED_RUNS_INVALID")

    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8"))
    if not isinstance(manifest, dict):
        raise SystemExit("MANIFEST_INVALID")

    if manifest.get("schema") != "catedralx_test_run_manifest_v1":
        raise SystemExit("MANIFEST_SCHEMA_INVALID")

    if manifest.get("head") != head:
        raise SystemExit(
            f"MANIFEST_HEAD_MISMATCH expected={head} actual={manifest.get('head')}"
        )

    runs = manifest.get("runs")
    if not isinstance(runs, list):
        raise SystemExit("MANIFEST_RUNS_INVALID")

    by_name = {}
    for run in runs:
        if not isinstance(run, dict):
            raise SystemExit("RUN_INVALID")
        name = run.get("suite")
        if name in by_name:
            raise SystemExit(f"DUPLICATE_SUITE {name}")
        by_name[name] = run

    if set(by_name) != EXPECTED_RUNS:
        raise SystemExit(
            f"SUITE_SET_MISMATCH expected={sorted(EXPECTED_RUNS)} "
            f"actual={sorted(by_name)}"
        )

    evidence = []
    executed_files = set()

    for name in sorted(EXPECTED_RUNS):
        run = by_name[name]
        expected_files_for_run = expected_runs[name]

        if run.get("head") != head:
            raise SystemExit(f"RUN_HEAD_MISMATCH {name}")

        if run.get("exit_code") != 0:
            raise SystemExit(f"RUN_FAILED {name}: {run.get('exit_code')}")

        passed = run.get("passed")
        if not isinstance(passed, int) or isinstance(passed, bool) or passed <= 0:
            raise SystemExit(f"RUN_COUNT_INVALID {name}")

        files = run.get("files")
        if files != expected_files_for_run:
            raise SystemExit(f"RUN_FILE_SET_MISMATCH {name}")

        command = run.get("command")
        if (
            not isinstance(command, list)
            or not command
            or not all(isinstance(part, str) for part in command)
            or not Path(command[0]).name.startswith("python")
            or command[1:] != ["-m", "pytest", "-q", *files]
        ):
            raise SystemExit(f"RUN_COMMAND_INVALID {name}")

        log_rel = run.get("log_file")
        expected_log_rel = f"docs/audit/evidence/test_runs/{name}.log"
        if log_rel != expected_log_rel:
            raise SystemExit(f"RUN_LOG_PATH_INVALID {name}")

        log_path = (root / log_rel).resolve()
        try:
            log_path.relative_to(root.resolve())
        except ValueError:
            raise SystemExit(f"RUN_LOG_OUTSIDE_REPO {name}")

        if not log_path.is_file():
            raise SystemExit(f"RUN_LOG_MISSING {name}")

        log_bytes = log_path.read_bytes()
        if not log_bytes:
            raise SystemExit(f"RUN_LOG_EMPTY {name}")

        log_text = log_bytes.decode("utf-8", errors="replace")
        match = re.search(r"(?m)^(\d+) passed(?:,| in |$)", log_text)
        if not match or int(match.group(1)) != passed:
            raise SystemExit(f"RUN_LOG_COUNT_MISMATCH {name}")

        duration = run.get("duration_seconds")
        if (
            not isinstance(duration, (int, float))
            or isinstance(duration, bool)
            or duration < 0
        ):
            raise SystemExit(f"RUN_DURATION_INVALID {name}")
        executed_at = run.get("executed_at_utc")
        if not isinstance(executed_at, str) or not executed_at:
            raise SystemExit(f"RUN_TIMESTAMP_INVALID {name}")

        executed_files.update(files)

        evidence.append({
            "suite": name,
            "head": head,
            "passed": passed,
            "exit_code": 0,
            "files": files,
            "command": command,
            "duration_seconds": duration,
            "executed_at_utc": executed_at,
            "log_file": log_rel,
            "log_sha256": sha256(log_bytes),
            "provenance": "manifest_log_consistency_checked",
        })

    # Validate every declared test reference against both the manifest and AST.
    cache = {}
    if not test_refs:
        raise SystemExit("TEST_REFERENCES_EMPTY")

    if any(
        not isinstance(ref, str) or "[STRIPPED" in ref or "::" not in ref
        for ref in test_refs
    ):
        raise SystemExit("INVALID_TEST_REFERENCE")

    # A test may legitimately support multiple invariants.
    # Validate each distinct node ID once; preserve associations in the artifact.
    for ref in dict.fromkeys(test_refs):

        parts = ref.split("::")
        rel = parts[0]

        if rel not in executed_files:
            raise SystemExit(f"TEST_FILE_NOT_EXECUTED {ref}")

        path = (root / rel).resolve()
        try:
            path.relative_to(root.resolve())
        except ValueError:
            raise SystemExit(f"TEST_REFERENCE_OUTSIDE_REPO {ref}")

        if not path.is_file() or not path.name.startswith("test_"):
            raise SystemExit(f"TEST_FILE_INVALID {ref}")

        if rel not in cache:
            cache[rel] = test_names(path)

        node_id = "::".join(parts[1:])
        if node_id not in cache[rel]:
            raise SystemExit(f"TEST_NODE_NOT_FOUND {ref}")

    metadata = {
        "path": str(manifest_path.relative_to(root)),
        "sha256": sha256(manifest_bytes),
        "head": head,
        "validated_suites": sorted(EXPECTED_RUNS),
        "reference_validation": "AST_EXISTENCE_AND_DECLARED_SUITE_MEMBERSHIP",
    }

    return evidence, metadata
