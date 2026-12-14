from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
ELITE = ROOT / "elite"

FUNCIONES_CLAVE = {
    "ensamblar_operacion",
    "preparar_intencion",
    "execute_order",
    "final_execution_guard",
    "verificar_autorizacion_ejecucion",
    "verificar_integridad_evidencia",
    "hash_evidencia_sostenibilidad",
    "evaluar_restricciones_sostenibilidad",
}


def familia_de(ruta: Path) -> str:
    try:
        rel = ruta.relative_to(ELITE)
    except ValueError:
        return "OTHER"
    return rel.parts[0].upper() if rel.parts else "OTHER"


def nombre_modulo(ruta: Path) -> str:
    rel = ruta.relative_to(ROOT).with_suffix("")
    return ".".join(rel.parts)


def extraer(ruta: Path) -> dict[str, Any]:
    src = ruta.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(ruta))

    llamadas: list[dict[str, Any]] = []
    imports: list[str] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)
        elif isinstance(node, ast.Import):
            for a in node.names:
                imports.append(a.name)

        if isinstance(node, ast.Call):
            fn = node.func
            nombre = None

            if isinstance(fn, ast.Name):
                nombre = fn.id
            elif isinstance(fn, ast.Attribute):
                nombre = fn.attr

            if nombre in FUNCIONES_CLAVE:
                llamadas.append(
                    {
                        "funcion": nombre,
                        "linea": node.lineno,
                    }
                )

    return {
        "archivo": str(ruta.relative_to(ROOT)),
        "modulo": nombre_modulo(ruta),
        "familia": familia_de(ruta),
        "imports": sorted(set(imports)),
        "llamadas_clave": llamadas,
    }


def main() -> None:
    modulos = [
        extraer(p)
        for p in sorted(ELITE.rglob("*.py"))
        if ".git" not in p.parts
    ]

    relaciones: list[dict[str, Any]] = []

    for m in modulos:
        for llamada in m["llamadas_clave"]:
            relaciones.append(
                {
                    "desde_archivo": m["archivo"],
                    "desde_familia": m["familia"],
                    "hacia_funcion": llamada["funcion"],
                    "linea": llamada["linea"],
                }
            )

    out = {
        "proyecto": "CatedralX",
        "relaciones": relaciones,
        "modulos": modulos,
    }

    out_json = ROOT / "architecture-relations.json"
    out_json.write_text(
        json.dumps(out, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("=== RELACIONES CLAVE ===")
    for r in relaciones:
        print(
            f"{r['desde_familia']} | {r['desde_archivo']} "
            f"L{r['linea']} → {r['hacia_funcion']}"
        )

    print(f"\nEvidencia generada: {out_json}")


if __name__ == "__main__":
    main()
