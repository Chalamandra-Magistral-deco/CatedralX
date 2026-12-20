#!/usr/bin/env python3
"""
K_interface_frontier.py

Generates the K interface frontier report between CatedralX and Agents.

Read-only. Zero mutations. No assertions without file evidence.

No-false-positives policy:
  - Only literal string matches (no fuzzy, no inference).
  - No bare-word matching ("agent", "catedral" alone are NOT reported).
  - Two tiers: DEFINITE (full repo name, endpoint env var) and
    PROBABLE (URL containing the other system's name).
  - Absence of findings = not found in filesystem scan, NOT 'does not exist'.

Does NOT touch E1* files. Expediente 3 — separate universe.
"""
import hashlib, json, os, re
from datetime import datetime, timezone
from pathlib import Path

HOME = Path.home()
REPO_CATEDRALX = HOME / "chalamandra/repos/CatedralX"
REPO_AGENTS   = HOME / "chalamandra/repos/chalamandra-agent-engine"

SCAN_EXTS = {".py", ".js", ".ts", ".tsx", ".jsx", ".json", ".yaml", ".yml",
             ".toml", ".env", ".sh", ".ini", ".cfg", ".md", ".txt"}
SKIP_DIRS  = {".git", "node_modules", "__pycache__", ".venv", "venv",
              "dist", "build", ".mypy_cache", ".pytest_cache", ".tox",
              "K_interfaz"}
SKIP_FILES = {"package-lock.json", "yarn.lock", "poetry.lock", "pnpm-lock.yaml",
              ".gitleaksignore", ".gitleaksigore", ".gitignore", ".DS_Store"}
MAX_FILE_BYTES      = 2_000_000
MAX_MATCHES_PER_FILE = 50

def patterns_for(repo_label: str):
    """Return patterns to search INSIDE repo_label, pointing at the OTHER system."""
    if repo_label == "catedralx":
        # looking for references to Agents
        return [
            ("agent_engine_repo_name", "DEFINITE",
             re.compile(r"chalamandra[_\-]agent[_\-]engine", re.I)),
            ("env_agents_endpoint", "DEFINITE",
             re.compile(r"\bAGENTS_(?:URL|ENDPOINT|HOST|BASE_URL|API_URL)\b")),
            ("url_subdomain_agents", "PROBABLE",
             re.compile(r"https?://(?:[A-Za-z0-9-]+\.)?agents\.[A-Za-z0-9.-]+")),
            ("url_repo_agent_engine", "PROBABLE",
             re.compile(r"https?://[A-Za-z0-9./_-]*agent[_\-]engine[A-Za-z0-9./_-]*")),
        ]
    # repo_label == "agents": looking for references to CatedralX
    return [
        ("catedralx_name", "PROBABLE",
         re.compile(r"\bcatedralx\b", re.I)),
        ("env_catedralx_endpoint", "DEFINITE",
         re.compile(r"\bCATEDRALX_(?:URL|ENDPOINT|HOST|BASE_URL|API_URL)\b")),
        ("url_catedralx", "PROBABLE",
         re.compile(r"https?://[A-Za-z0-9.-]*catedralx[A-Za-z0-9.-]*")),
    ]

def walk(root: Path):
    if not root.is_dir():
        return
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS]
        for fn in fns:
            if fn in SKIP_FILES:
                continue
            p = Path(dp) / fn
            if p.suffix.lower() not in SCAN_EXTS:
                continue
            try:
                if p.stat().st_size > MAX_FILE_BYTES:
                    continue
            except OSError:
                continue
            yield p

def scan(path: Path, patterns):
    try:
        text = path.read_text(encoding="utf-8", errors="strict")
    except (UnicodeDecodeError, OSError):
        return
    hits = 0
    for pid, tier, regex in patterns:
        for m in regex.finditer(text):
            if hits >= MAX_MATCHES_PER_FILE:
                return
            line_no = text.count("\n", 0, m.start()) + 1
            yield {
                "pattern_id": pid,
                "tier": tier,
                "file": str(path),
                "line": line_no,
                "match": m.group(0)[:200],
            }
            hits += 1

def main():
    import argparse
    ap = argparse.ArgumentParser(
        description="K interface frontier scanner (CatedralX ↔ Agents, expediente 3).",
    )
    ap.add_argument("--output-dir", default=None,
                    help="Directorio de salida (default: ./K_interfaz)")
    args = ap.parse_args()

    cwd = Path.cwd()
    out_dir = Path(args.output_dir) if args.output_dir else cwd / "K_interfaz"
    out_dir.mkdir(exist_ok=True)

    report = {
        "schema": "CM-AUDIT-K-INTERFACE/1",
        "expediente": 3,
        "name": "Interface Frontier — CatedralX ↔ Agents",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "read_only": True,
        "universes": {
            "catedralx": {"root": str(REPO_CATEDRALX), "exists": REPO_CATEDRALX.is_dir()},
            "agents":   {"root": str(REPO_AGENTS),   "exists": REPO_AGENTS.is_dir()},
        },
        "caveats": [
            "Reports literal string matches only.",
            "Does NOT verify runtime behavior, permissions, contracts, or authorization.",
            "Absence of findings = not found in filesystem scan, NOT 'does not exist'.",
            "All findings require manual review before any interface claim.",
            "Expediente 3. Separate universe. Must NOT be merged with Expedientes 0/1/2.",
        ],
        "findings": {
            "catedralx_to_agents": [],
            "agents_to_catedralx": [],
        },
        "summary": {
            "files_scanned_catedralx": 0,
            "files_scanned_agents": 0,
            "total_matches": 0,
            "definite_matches": 0,
            "probable_matches": 0,
            "c2a_matches": 0,
            "a2c_matches": 0,
            "distinct_files_with_matches": 0,
        },
    }

    for p in walk(REPO_CATEDRALX):
        report["summary"]["files_scanned_catedralx"] += 1
        for m in scan(p, patterns_for("catedralx")):
            report["findings"]["catedralx_to_agents"].append(m)
            report["summary"]["total_matches"] += 1
            report["summary"]["c2a_matches"] += 1
            report["summary"][f"{m['tier'].lower()}_matches"] += 1

    for p in walk(REPO_AGENTS):
        report["summary"]["files_scanned_agents"] += 1
        for m in scan(p, patterns_for("agents")):
            report["findings"]["agents_to_catedralx"].append(m)
            report["summary"]["total_matches"] += 1
            report["summary"]["a2c_matches"] += 1
            report["summary"][f"{m['tier'].lower()}_matches"] += 1

    distinct = set()
    for bucket in report["findings"].values():
        for m in bucket:
            distinct.add(m["file"])
    report["summary"]["distinct_files_with_matches"] = len(distinct)

    json_out = out_dir / "K_interface_frontier.json"
    json_out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8")

    def render(bucket_name, items):
        lines = [f"### {bucket_name}", ""]
        if not items:
            lines.append("_No matches in filesystem scan._")
            lines.append("")
            return lines
        for m in items:
            lines.append(f"- **{m['tier']}** `{m['pattern_id']}` — `{m['file']}:{m['line']}`")
            lines.append(f"  - `{m['match']}`")
        lines.append("")
        return lines

    md  = ["# K — Interface Frontier: CatedralX ↔ Agents", "",
           f"Generated: {report['generated_at']}", "",
           "**Expediente 3** — separate universe. Do NOT merge with Expedientes 0, 1, 2.",
           "", "## Caveats", ""]
    md += [f"- {c}" for c in report["caveats"]]
    md += ["", "## Universes", "",
           f"- CatedralX: `{REPO_CATEDRALX}` — exists: **{report['universes']['catedralx']['exists']}**",
           f"- Agents:   `{REPO_AGENTS}` — exists: **{report['universes']['agents']['exists']}**",
           "", "## Summary", "",
           f"- Files scanned (CatedralX): **{report['summary']['files_scanned_catedralx']}**",
           f"- Files scanned (Agents): **{report['summary']['files_scanned_agents']}**",
           f"- Total matches: **{report['summary']['total_matches']}**",
           f"  - DEFINITE: **{report['summary']['definite_matches']}**",
           f"  - PROBABLE: **{report['summary']['probable_matches']}**",
           f"  - CatedralX → Agents: **{report['summary']['c2a_matches']}**",
           f"  - Agents → CatedralX: **{report['summary']['a2c_matches']}**",
           f"- Distinct files with matches: **{report['summary']['distinct_files_with_matches']}**",
           ""]
    md += render("CatedralX → Agents", report["findings"]["catedralx_to_agents"])
    md += render("Agents → CatedralX", report["findings"]["agents_to_catedralx"])
    md += ["## What this report does NOT claim", "",
           "- Interface certified: **no**.",
           "- Runtime behavior verified: **no**.",
           "- Permissions verified: **no**.",
           "- Contracts verified: **no**.",
           "- Absence of findings = absence of interface: **no**.",
           "- Mergeable with Expedientes 0/1/2: **no**.", ""]

    md_out = out_dir / "K_interface_frontier.md"
    md_out.write_text("\n".join(md) + "\n", encoding="utf-8")

    s = report["summary"]
    print(f"Wrote: {json_out}")
    print(f"Wrote: {md_out}")
    print()
    print(f"Files scanned:  CatedralX={s['files_scanned_catedralx']}  Agents={s['files_scanned_agents']}")
    print(f"Total matches:  {s['total_matches']}")
    print(f"  DEFINITE:     {s['definite_matches']}")
    print(f"  PROBABLE:     {s['probable_matches']}")
    print(f"  CatedralX → Agents: {s['c2a_matches']}")
    print(f"  Agents → CatedralX: {s['a2c_matches']}")
    print()
    print("Expediente 3. Separate universe. No interface certified.")
    print("All findings require manual review.")

if __name__ == "__main__":
    main()
