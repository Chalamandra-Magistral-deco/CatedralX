"""Regression: todo módulo versionado que usa `logger` debe definirlo a nivel módulo."""
import ast
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _tracked_python_files():
    out = subprocess.run(
        ["git", "ls-files", "-z", "--", "*.py"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout
    return [ROOT / p for p in out.split("\0") if p and not p.startswith("tests/")]


def _logger_bound_at_module_level(tree):
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "logger" for t in node.targets
        ):
            return True
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) \
                and node.target.id == "logger":
            return True
        if isinstance(node, ast.Import) and any(
            (a.asname or a.name.split(".")[0]) == "logger" for a in node.names
        ):
            return True
        if isinstance(node, ast.ImportFrom) and any(
            (a.asname or a.name) == "logger" for a in node.names
        ):
            return True
    return False


def test_logger_defined_at_module_level():
    offenders = []
    for path in _tracked_python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        uses_logger = any(
            isinstance(n, ast.Name) and n.id == "logger"
            and isinstance(n.ctx, ast.Load)
            for n in ast.walk(tree)
        )
        if uses_logger and not _logger_bound_at_module_level(tree):
            offenders.append(str(path.relative_to(ROOT)))
    assert not offenders, f"Módulos usan logger sin definirlo a nivel módulo: {offenders}"
