from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ELITE = ROOT / "elite"

FAMILIAS = {
    "REASON": "SCX / Integración cognitiva",
    "FEX": "Evidencia, sostenibilidad y feedback",
    "DSX": "Defensa y guardias",
    "AEX": "Acción / intención",
    "MCX": "Cálculo / métricas",
    "ENERGY": "Metabolismo / presupuesto",
    "MSX": "Procedencia / ledger",
}


def familia_de(ruta: Path) -> str:
    try:
        rel = ruta.relative_to(ELITE)
    except ValueError:
        return "OTHER"
    if not rel.parts:
        return "OTHER"
    return rel.parts[0].upper()


def extraer_modulo(ruta: Path) -> dict[str, Any]:
    src = ruta.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(ruta))

    clases: list[dict[str, Any]] = []
    funciones: list[dict[str, Any]] = []
    imports: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            metodos = [
                n.name
                for n in node.body
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            ]
            clases.append(
                {
                    "nombre": node.name,
                    "linea": node.lineno,
                    "metodos": metodos,
                    "docstring": ast.get_docstring(node),
                }
            )

        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.col_offset == 0:
                funciones.append(
                    {
                        "nombre": node.name,
                        "linea": node.lineno,
                        "docstring": ast.get_docstring(node),
                    }
                )

        elif isinstance(node, ast.Import):
            for alias in node.names:
                imports.append(alias.name)

        elif isinstance(node, ast.ImportFrom):
            if node.module:
                imports.append(node.module)

    return {
        "archivo": str(ruta.relative_to(ROOT)),
        "familia": familia_de(ruta),
        "clases": clases,
        "funciones": funciones,
        "imports": sorted(set(imports)),
    }


def main() -> None:
    if not ELITE.exists():
        raise SystemExit(f"No existe: {ELITE}")

    modulos = [
        extraer_modulo(p)
        for p in sorted(ELITE.rglob("*.py"))
        if ".git" not in p.parts
    ]

    mapa: dict[str, Any] = {
        "proyecto": "CatedralX",
        "rama": "fix/audit-portability-20261214",
        "descripcion": "Mapa estático de familias, módulos, clases y funciones",
        "familias": FAMILIAS,
        "modulos": modulos,
    }

    out_json = ROOT / "architecture-map.json"
    out_json.write_text(
        json.dumps(mapa, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("=== FAMILIAS ===")
    for familia, desc in FAMILIAS.items():
        mods = [m for m in modulos if m["familia"] == familia]
        print(f"\n{familia} — {desc}")
        for m in mods:
            print(f"  • {m['archivo']}")
            for c in m["clases"]:
                print(f"      class {c['nombre']} (L{c['linea']})")
            for f in m["funciones"]:
                print(f"      def {f['nombre']} (L{f['linea']})")

    print(f"\nEvidencia generada: {out_json}")


if __name__ == "__main__":
    main()
