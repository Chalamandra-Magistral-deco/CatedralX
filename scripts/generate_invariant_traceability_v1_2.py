#!/usr/bin/env python3
"""Generate invariant traceability v1.2 from v1.1 plus audited corrections.

Fail-closed: every declared anchor pattern must exist at the evaluated HEAD.
This artifact records static/test evidence only. It does not certify runtime.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from collections import Counter
from pathlib import Path
from invariant_test_evidence import load_test_evidence

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs" / "audit" / "invariant_traceability_v1_1.json"
OUTPUT = ROOT / "docs" / "audit" / "invariant_traceability_v1_2.json"
EXPECTED_HEAD = "eb641b61e114bd26059481cb9a4165923f9ee256"
VALIDATION_FILES = [
    "tests/test_acceptance_contract.py",
    "tests/test_order_safety.py",
    "tests/test_dsx_mcx_contracts.py",
    "tests/test_resource_monitor.py",
    "tests/test_sustainability_governance.py",
    "tests/test_user_feedback.py",
    "tests/test_economic_cycle.py",
    "tests/test_hormonal_state_integrity.py",
    "tests/test_cathedral_vectors.py",
    "tests/test_action_contract.py",
    "tests/test_mcx_ganancias.py",
    "tests/test_cognitive_state.py",
    "tests/test_dispatch_agents.py",
    "tests/test_trace_propagation.py",
]

# anchors: (file, regex, context_lines)
SUITE_A_FILES = [
    "tests/test_dsx_mcx_contracts.py",
    "tests/test_acceptance_contract.py",
    "tests/test_action_contract.py",
    "tests/test_cathedral_vectors.py",
    "tests/test_user_feedback.py",
    "tests/test_mcx_ganancias.py",
    "tests/test_chalamandra_master_cycle.py",
]
SUITE_B_FILES = [
    "tests/test_hormonal_state_integrity.py",
    "tests/test_dispatch_agents.py",
    "tests/test_dispatch_authorized_cycles.py",
    "tests/test_sustainability_governance.py",
    "tests/test_chalamandra_master_cycle.py",
    "tests/test_order_safety.py",
    "tests/test_trace_propagation.py",
    "tests/test_runtime_boundary_evidence.py",
]

CORRECTIONS = {
    "K1-AEX-EXEC": {
        "declaration": "execute_order() retorna DENIED y no ejecuta órdenes en el path AEX auditado",
        "static_status": "VERIFICADO_ESTÁTICAMENTE",
        "test_status": "PASADO_SUITE_A",
        "test_refs": [
            "tests/test_cathedral_vectors.py::test_action_boundary_never_executes",
            "tests/test_action_contract.py::test_operator_never_claims_live_execution_is_authorized",
        ],
        "notes": "Runtime operacional pendiente. No se afirma ausencia global de otros ejecutores fuera del path auditado.",
        "anchors": [
            ("elite/AEX/ejecutor.py", r"def execute_order", 8),
            ("elite/AEX/ejecutor.py", r"DENIED", 2),
        ],
    },
    "K1-AEX-INTENT": {
        "declaration": "El handoff AEX es review-only bloqueado; puede conservar candidato direccional y tamaño, pero ejecucion_autorizada/trading/orders permanecen False",
        "static_status": "VERIFICADO_ESTÁTICAMENTE",
        "test_status": "PASADO_SUITE_A",
        "test_refs": [
            "tests/test_action_contract.py::test_action_boundary_normalizes_without_enabling_execution",
            "tests/test_acceptance_contract.py::test_acceptance_real_orchestrator_passes_authenticated_fex_to_dsx_but_aex_stays_review_only",
        ],
        "notes": "HOLD/tamaño cero se fuerza ante panic, bloqueo DSX final o firma inválida; no en todo paso válido.",
        "anchors": [
            ("elite/AEX/ejecutor.py", r"def preparar_intencion", 12),
            ("elite/AEX/DECISION/operador.py", r'"ejecucion_autorizada": False', 4),
            ("elite/REASON/orchestrator.py", r'BLOCKED_REVIEW_ONLY', 3),
        ],
    },
    "K1-DSX-AUTH": {
        "declaration": "DSX emite autorización firmada ligada a contexto de revisión tamaño cero; no autoriza ejecución financiera",
        "static_status": "PARCIAL_ESTÁTICO",
        "test_status": "PASADO_SUITE_A_B_PARCIAL",
        "test_refs": [
            "tests/test_acceptance_contract.py::test_acceptance_real_orchestrator_rejects_expired_or_invalid_dsx_authorization",
            "tests/test_order_safety.py::test_operator_filters_never_claim_explicit_execution_authorization",
        ],
        "notes": "Pendiente enumerar exhaustivamente todos los retornos alternativos de guards en v1.2.",
        "anchors": [
            ("elite/DSX/DEFENSE/guards.py", r"financial_execution_authorized", 1),
            ("elite/REASON/orchestrator.py", r'"tamano": 0\.0', 3),
            ("elite/REASON/orchestrator.py", r"verificar_autorizacion_ejecucion", 2),
        ],
    },
    "K1-DSX-TTL": {
        "declaration": "La autorización DSX usa TTL de 30s y keyring versionado o secreto legacy permitido",
        "static_status": "VERIFICADO_ESTÁTICAMENTE",
        "test_status": "PASADO_SUITE_B",
        "test_refs": ["tests/test_order_safety.py::test_dsx_authorization_expires_after_ttl"],
        "notes": "Legacy secret es ventana de compatibilidad declarada, no equivalencia permanente.",
        "anchors": [
            ("elite/DSX/DEFENSE/guards.py", r"DSX_AUTH_TTL_SECONDS|TTL.*30|30.*TTL", 2),
            ("elite/DSX/DEFENSE/guards.py", r"def _dsx_auth_keyring", 20),
        ],
    },
    "K1-DSX-PANIC": {
        "declaration": "El archivo panic bloquea los guards DSX que reciben panic y fuerza HOLD en el handoff orchestrator",
        "static_status": "PARCIAL_ESTÁTICO",
        "test_status": "PASADO_SUITE_A",
        "test_refs": [
            "tests/test_dsx_mcx_contracts.py::TestDSXDefenseContracts::test_cognitive_execution_guard_vetos_on_panic",
            "tests/test_acceptance_contract.py::test_acceptance_real_orchestrator_emergency_panic_blocks_final_handoff",
        ],
        "notes": "No se declara bloqueo inmediato de todos los guards del repo; hay lecturas separadas del path panic.",
        "anchors": [
            ("elite/DSX/DEFENSE/defense.py", r"def _panic_path", 8),
            ("elite/REASON/orchestrator.py", r"panic_active = defense\._panic_path\(\)\.exists\(\)", 2),
            ("elite/REASON/orchestrator.py", r'"panic_active"', 2),
        ],
    },
    "K1-DSX-RES": {
        "declaration": "hay_suficiente_recurso aplica umbrales RAM/CPU; integración como gate de ejecución no queda probada por el ancla",
        "static_status": "PARCIAL_ESTÁTICO",
        "test_status": "EXISTE_NO_CORRIDO_EN_SUITE_A_B",
        "test_refs": ["tests/test_resource_monitor.py"],
        "notes": "Pendiente mapear callers y correr test_resource_monitor en evidencia v1.2.",
        "anchors": [
            ("elite/DSX/DEFENSE/guardian_ram.py", r"def hay_suficiente_recurso", 12),
            ("elite/DSX/DEFENSE/guardian_ram.py", r"85|90", 1),
        ],
    },
    "K1-DSX-FEX-VERIFY": {
        "declaration": "DSX verifica hash canónico y firma HMAC de evidencia FEX sin recalcular métricas desde inputs",
        "static_status": "VERIFICADO_ESTÁTICAMENTE",
        "test_status": "PASADO_SUITE_A_B",
        "test_refs": [
            "tests/test_acceptance_contract.py::test_acceptance_dsx_rejects_missing_disconnected_and_tampered_fex_report",
            "tests/test_sustainability_governance.py::test_fex_legacy_evidence_remains_verifiable_during_key_overlap",
        ],
        "notes": "Legacy sin evidence_key_id verifica durante overlap; al retirar clave legacy falla cerrado.",
        "anchors": [
            ("elite/FEX/GOVERNANCE/sustainability.py", r"def hash_evidencia_sostenibilidad", 6),
            ("elite/FEX/GOVERNANCE/sustainability.py", r"def verificar_integridad_evidencia", 18),
            ("elite/DSX/DEFENSE/guards.py", r"verificar_integridad_evidencia|sustainability_evidence_integrity_failed", 2),
        ],
    },
    "K1-FEX-RETRAIN": {
        "declaration": "Los outputs FEX feedback auditados declaran automatic_retraining=False y no disparan reentrenamiento automático",
        "static_status": "PARCIAL_ESTÁTICO",
        "test_status": "PASADO_SUITE_A_PARCIAL",
        "test_refs": [
            "tests/test_acceptance_contract.py::test_acceptance_feedback_report_keeps_trading_and_retraining_disabled",
            "tests/test_user_feedback.py::test_summary_waits_for_sample_then_recommends_review_without_auto_change",
        ],
        "notes": "Ambigüedad de ubicación se resuelve como anchor_set; no se afirma todo output FEX posible. Otros outputs automatic_retraining=False fuera del anchor_set.",
        "anchors": [
            ("elite/FEX/FEEDBACK/feedback_loop.py", r"automatic_retraining", 2),
            ("elite/FEX/FEEDBACK/user_feedback.py", r"automatic_retraining|auto_change|sin.*autom", 2),
        ],
    },
    "K1-FEX-TRADE": {
        "declaration": "El ciclo económico FEX auditado declara trading_enabled=False en sus salidas gobernadas",
        "static_status": "PARCIAL_ESTÁTICO",
        "test_status": "EXISTE_NO_CORRIDO_EN_SUITE_A_B",
        "test_refs": ["tests/test_economic_cycle.py"],
        "notes": "Literal repetido no prueba ausencia de override en todos los paths.",
        "anchors": [("elite/FEX/GOVERNANCE/economic_cycle.py", r"trading_enabled", 1)],
    },
    "K1-KEY-ISO": {
        "declaration": "DSX, FEX y HORMONAS usan namespaces de entorno de keyring distintos; igualdad de valores configurados no está prohibida por código",
        "static_status": "PARCIAL_ARQUITECTÓNICO",
        "test_status": "PASADO_SUITE_B_PARCIAL",
        "test_refs": [
            "tests/test_order_safety.py",
            "tests/test_sustainability_governance.py",
            "tests/test_hormonal_state_integrity.py::test_state_signed_with_retired_key_fails_closed",
        ],
        "notes": "Aislamiento de namespace DSX/FEX/HORMONAS verificado; snapshot y dispatch JWT son namespaces separados fuera del alcance declarado. Aislamiento criptográfico operacional pendiente. Evidencia v1.1 CATEDRALX_DSX_KEYRING superseded por CATEDRALX_DSX_AUTH_KEYRING.",
        "anchors": [
            ("elite/DSX/DEFENSE/guards.py", r"CATEDRALX_DSX_AUTH_KEYRING", 1),
            ("elite/FEX/GOVERNANCE/sustainability.py", r"CATEDRALX_FEX_KEYRING", 1),
            ("elite/REASON/procesador.py", r"CATEDRALX_HORMONAS_KEYRING", 1),
        ],
    },
    "K1-MCX-CALC": {
        "declaration": "MCX homeostasis/ganancias calculan métricas y declaran no ejecución; ganancias ledger es append-only con side effect de persistencia",
        "static_status": "PARCIAL_ESTÁTICO",
        "test_status": "PASADO_SUITE_A_PARCIAL",
        "test_refs": [
            "tests/test_cathedral_vectors.py::test_mcx_outputs_are_bounded_and_defensive",
            "tests/test_mcx_ganancias.py::test_append_only_ledger_marks_no_order_execution",
        ],
        "notes": "No se declara cálculo puro global de MCX.",
        "anchors": [
            ("elite/MCX/OPTIMIZE/homeostasis.py", r"orders_allowed", 1),
            ("elite/MCX/OPTIMIZE/ganancias.py", r"orders_executed_by_this_module|orders_created|orders_executed", 2),
        ],
    },
    "K1-REASON-LIVE": {
        "declaration": "El contrato central declara LIVE_DEFAULT_ENABLED=False; override operacional no queda excluido por la constante",
        "static_status": "PARCIAL_ESTÁTICO",
        "test_status": "PASADO_SUITE_A_PARCIAL",
        "test_refs": ["tests/test_cognitive_state.py::test_integrated_report_keeps_trading_disabled_and_unknowns_explicit"],
        "notes": "Pendiente mapear consumidores y overrides de LIVE_DEFAULT_ENABLED.",
        "anchors": [("elite/REASON/core_contract.py", r"LIVE_DEFAULT_ENABLED\s*=\s*False", 2)],
    },
    "K1-REASON-GATES": {
        "declaration": "Orchestrator aplica gates neural, hamiltoniano, DSX cognitivo/final, panic y firma antes del handoff review-only",
        "static_status": "PARCIAL_ESTÁTICO",
        "test_status": "PASADO_SUITE_A_PARCIAL",
        "test_refs": [
            "tests/test_acceptance_contract.py::test_acceptance_real_orchestrator_blocks_missing_fex_and_aex_handoff",
            "tests/test_acceptance_contract.py::test_acceptance_real_orchestrator_emergency_panic_blocks_final_handoff",
        ],
        "notes": "Neural marca hard_block; hamiltoniano fuerza hold analítico sin marcar hard_block directamente. Faltan tests nombrados neural/hamiltoniano.",
        "anchors": [
            ("elite/REASON/orchestrator.py", r"neural_block = True", 4),
            ("elite/REASON/orchestrator.py", r"HAMILTONIAN_PROTECTION_LIMIT", 4),
            ("elite/REASON/orchestrator.py", r"final_execution_guard", 4),
            ("elite/REASON/orchestrator.py", r"dsx_signature_valid", 2),
        ],
    },
    "K1-H03-SIGN": {
        "declaration": "Persistencia hormonal requiere HMAC-SHA256 válido; unsigned legacy se rechaza hasta migración explícita con backup",
        "static_status": "VERIFICADO_ESTÁTICAMENTE",
        "test_status": "PASADO_SUITE_B",
        "test_refs": [
            "tests/test_hormonal_state_integrity.py::test_unsigned_legacy_state_is_rejected_until_explicit_migration",
            "tests/test_hormonal_state_integrity.py::test_legacy_migration_refuses_to_overwrite_existing_backup",
            "tests/test_hormonal_state_integrity.py::test_removing_integrity_from_signed_state_is_rejected",
        ],
        "notes": "Deriva documental en docstrings legacy; comportamiento fail-closed.",
        "anchors": [
            ("elite/REASON/procesador.py", r"def _verify_state_integrity", 16),
            ("elite/REASON/procesador.py", r"def migrar_estado_legacy", 10),
            ("elite/REASON/procesador.py", r"def guardar", 18),
        ],
    },
    "K1-DISP-SSRF": {
        "declaration": "Dispatch valida URL destino; HTTP privado requiere opt-in explícito y loopback es el camino local auditado",
        "static_status": "PARCIAL_ESTÁTICO",
        "test_status": "PASADO_SUITE_B_PARCIAL",
        "test_refs": [
            "tests/test_dispatch_agents.py::test_private_network_http_requires_explicit_opt_in",
            "tests/test_dispatch_agents.py::test_private_network_http_allowed_only_with_explicit_opt_in",
        ],
        "notes": "Pendiente declarar alcance DNS/redirect/HTTPS público con evidencia específica.",
        "anchors": [("elite/bin/dispatch_agents.py", r"def _validate_api_url", 34)],
    },
    "K1-DISP-JWT": {
        "declaration": "Dispatch emisor firma JWT HS256 con exp=iat+60 usando secreto dedicado; verificación receptora es externa a CatedralX",
        "static_status": "PARCIAL_ESTÁTICO",
        "test_status": "PASADO_SUITE_B_EMISOR",
        "test_refs": ["tests/test_dispatch_agents.py"],
        "notes": "Secreto real CHALAMANDRA_CATEDRALX_JWT_SECRET; longitud mínima y receptor Agents pendientes de evidencia. Evidencia v1.1 CATEDRALX_DISPATCH_SECRET superseded.",
        "anchors": [
            ("elite/bin/dispatch_agents.py", r"def _make_service_jwt", 18),
            ("elite/bin/dispatch_agents.py", r'"Authorization": "Bearer "', 2),
        ],
    },
    "K1-DISP-TRACE": {
        "declaration": "Dispatch emisor valida/genera traceparent W3C y rechaza trace_id cero o formato inválido",
        "static_status": "VERIFICADO_ESTÁTICAMENTE",
        "test_status": "PASADO_SUITE_B_PARCIAL",
        "test_refs": ["tests/test_dispatch_agents.py", "tests/test_trace_propagation.py"],
        "notes": "Trace propagation de orchestrator no sustituye test directo de traceparent malformado.",
        "anchors": [("elite/bin/dispatch_agents.py", r"def _make_traceparent", 14)],
    },
}

REFINED_TEST_REFS = {
    "K1-DSX-RES": {
        "test_refs": [
            "tests/test_resource_monitor.py::test_resource_gate_allows_usage_below_thresholds",
            "tests/test_resource_monitor.py::test_resource_gate_respects_thresholds",
            "tests/test_resource_monitor.py::test_ram_risk_is_normalized_and_clamped",
            "tests/test_resource_monitor.py::test_bunker_uses_the_required_resource_monitor",
        ],
        "notes": "VALIDATION_226 corrió test_resource_monitor; integración como gate de ejecución y mapeo de callers siguen pendientes.",
        "validation_status": "PASADO_VALIDATION_226_PARCIAL",
    },
    "K1-FEX-TRADE": {
        "test_refs": [
            "tests/test_economic_cycle.py::test_cycle_requires_ordered_explicit_approval_and_stays_non_operational",
            "tests/test_economic_cycle.py::test_catedral_cli_exposes_governed_impact_report",
        ],
        "notes": "VALIDATION_226 corrió el ciclo económico; trading_enabled=False en salidas gobernadas no prueba ausencia de override en todos los paths.",
        "validation_status": "PASADO_VALIDATION_226_PARCIAL",
    },
    "K1-KEY-ISO": {
        "test_refs": [
            "tests/test_order_safety.py::test_versioned_dsx_and_fex_key_rotation_keeps_overlap_then_rejects_retired_keys",
            "tests/test_order_safety.py::test_versioned_keyrings_fail_closed_on_missing_active_key",
            "tests/test_order_safety.py::test_versioned_keyrings_fail_closed_for_unknown_key_ids",
            "tests/test_sustainability_governance.py::test_fex_legacy_evidence_remains_verifiable_during_key_overlap",
            "tests/test_sustainability_governance.py::test_fex_keyring_invalid_configuration_fails_closed",
            "tests/test_hormonal_state_integrity.py::test_state_signed_with_retired_key_fails_closed",
            "tests/test_order_safety.py::test_versioned_keyrings_keep_overlap_keys_verifiable_during_rotation",
        ],
        "notes": "Aislamiento de namespace DSX/FEX/HORMONAS verificado; snapshot y dispatch JWT son namespaces separados fuera del alcance declarado. Refs prueban rotación y fail-closed por namespace; no prueban rechazo cruzado DSX-FEX ni prohiben igualdad de valores configurados. Aislamiento criptográfico operacional pendiente. Evidencia v1.1 CATEDRALX_DSX_KEYRING superseded por CATEDRALX_DSX_AUTH_KEYRING.",
        "validation_status": "PASADO_VALIDATION_226_PARCIAL",
    },
    "K1-DISP-SSRF": {
        "test_refs": [
            "tests/test_dispatch_agents.py::test_private_network_http_requires_explicit_opt_in",
            "tests/test_dispatch_agents.py::test_private_network_http_allowed_only_with_explicit_opt_in",
            "tests/test_dispatch_agents.py::test_private_http_opt_in_still_rejects_public_destination",
        ],
        "validation_status": "PASADO_VALIDATION_226_PARCIAL",
    },
    "K1-DISP-JWT": {
        "test_refs": [
            "tests/test_dispatch_agents.py::test_dispatch_task_posts_payload_with_scoped_short_lived_jwt",
            "tests/test_dispatch_agents.py::test_dispatch_requires_jwt_secret",
        ],
        "validation_status": "PASADO_VALIDATION_226_EMISOR",
    },
    "K1-DISP-TRACE": {
        "test_refs": [
            "tests/test_dispatch_agents.py::test_dispatch_sends_w3c_traceparent",
            "tests/test_dispatch_agents.py::test_dispatch_rejects_invalid_w3c_traceparent",
            "tests/test_trace_propagation.py::test_execute_cycle_propagates_explicit_trace_id_and_provenance",
            "tests/test_trace_propagation.py::test_execute_cycle_generates_trace_and_cycle_provenance",
            "tests/test_trace_propagation.py::test_execute_cycle_rejects_invalid_explicit_trace_id",
        ],
        "notes": "Test directo de traceparent malformado existe en dispatch emisor; recepción y propagación en Agents pendientes de evidencia externa.",
        "validation_status": "PASADO_VALIDATION_226",
    },
}

for _inv_id, _override in REFINED_TEST_REFS.items():
    CORRECTIONS[_inv_id].update(_override)

PARTIAL_REASONS = {
    "K1-FEX-TRADE": "Correspondencia parcial justificada: el test prueba salidas gobernadas del ciclo económico auditado; no inventaría todos los paths de override ni prueba ausencia global de trading. Cierre requiere inventario de asignaciones y callers de trading_enabled con evidencia negativa de override.",
    "K1-KEY-ISO": "Correspondencia parcial justificada: las refs prueban namespaces distintos, rotación y fail-closed por keyring; no hay test de rechazo cruzado DSX-FEX y la igualdad de valores configurados no está prohibida por código. Cierre requiere test cruzado DSX-FEX y decisión de política sobre igualdad de valores.",
}
for _inv_id, _reason in PARTIAL_REASONS.items():
    CORRECTIONS[_inv_id]["partial_reason"] = _reason

def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

def validation_status(corr: dict) -> str:
    if "validation_status" in corr:
        return corr["validation_status"]
    status = corr["test_status"]
    if status.endswith("_EMISOR"):
        return "PASADO_VALIDATION_226_EMISOR"
    if status.endswith("_PARCIAL") or status.startswith("EXISTE_"):
        return "PASADO_VALIDATION_226_PARCIAL"
    return "PASADO_VALIDATION_226"

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def anchors_for(specs) -> list[dict]:
    anchors = []
    for rel, pattern, context in specs:
        path = ROOT / rel
        lines = path.read_text(encoding="utf-8").splitlines()
        regex = re.compile(pattern)
        matches = [i for i, line in enumerate(lines) if regex.search(line)]
        if not matches:
            raise SystemExit(f"ANCHOR_NOT_FOUND {rel} :: {pattern}")
        for idx in matches[:12]:
            start = max(0, idx - context)
            end = min(len(lines), idx + context + 1)
            snippet = "\n".join(line.rstrip() for line in lines[start:end])
            anchors.append({
                "file": rel,
                "lines": f"{start + 1}-{end}",
                "pattern": pattern,
                "snippet_sha256": sha256_bytes(snippet.encode("utf-8")),
            })
    return anchors

def main() -> None:
    current_head = git("rev-parse", "HEAD")
    ancestor = subprocess.run(
        ["git", "merge-base", "--is-ancestor", EXPECTED_HEAD, current_head],
        cwd=ROOT,
    )
    if ancestor.returncode != 0:
        raise SystemExit(
            f"EVALUATED_HEAD_NOT_ANCESTOR evaluated={EXPECTED_HEAD} current={current_head}"
        )
    evaluated_diff = subprocess.run(
        ["git", "diff", "--quiet", EXPECTED_HEAD, "--", "elite", "tests"],
        cwd=ROOT,
    )
    if evaluated_diff.returncode == 1:
        raise SystemExit("EVALUATED_CODE_CHANGED elite/tests differ from evaluated HEAD")
    if evaluated_diff.returncode != 0:
        raise SystemExit(f"EVALUATED_DIFF_FAILED exit={evaluated_diff.returncode}")
    head = EXPECTED_HEAD
    source_bytes = SOURCE.read_bytes()
    source = json.loads(source_bytes.decode("utf-8"))
    invariants = []
    for inv in source["invariants"]:
        corr = CORRECTIONS.get(inv["id"])
        if corr is None:
            raise SystemExit(f"MISSING_CORRECTION {inv['id']}")
        anchors = anchors_for(corr["anchors"])
        first = anchors[0]
        item = dict(inv)
        item.update({
            "declaration": corr["declaration"],
            "control_point": {
                "file": first["file"],
                "lines": first["lines"],
                "snippet_sha": first["snippet_sha256"][:12],
                "snippet_sha256": first["snippet_sha256"],
            },
            "anchor_set": anchors,
            "static_status": corr["static_status"],
            "runtime_status": "PENDIENTE_RUNTIME",
            "test_status": corr["test_status"],
            "validation_status": validation_status(corr),
            "partial_reason": corr.get("partial_reason"),
            "test_refs": corr["test_refs"],
            "provenance_status": "ANCLADO_EN_HEAD_EVALUADO",
            "notes": corr["notes"],
            "source_evidence_v1_1": inv.get("evidence"),
            "evidence": {
                "type": "static_anchor_search",
                "method": "Regex anchor search at evaluated HEAD with full SHA-256 snippet hashes",
                "result": f"{len(anchors)} anchor(s) found",
            },
        })
        item.pop("has_location_ambiguity", None)
        invariants.append(item)

    all_test_refs = [
        ref
        for invariant in invariants
        for ref in invariant.get("test_refs", [])
    ]
    test_evidence, manifest_metadata = load_test_evidence(
        root=ROOT,
        head=head,
        expected_runs={
            "A": SUITE_A_FILES,
            "B": SUITE_B_FILES,
            "VALIDATION_226": VALIDATION_FILES,
        },
        test_refs=all_test_refs,
    )

    summary = {
        "total_invariants": len(invariants),
        "by_domain": dict(sorted(Counter(i["domain"] for i in invariants).items())),
        "by_static_status": dict(sorted(Counter(i["static_status"] for i in invariants).items())),
        "by_test_status": dict(sorted(Counter(i["test_status"] for i in invariants).items())),
        "by_validation_status": dict(sorted(Counter(i["validation_status"] for i in invariants).items())),
        "by_runtime_status": dict(sorted(Counter(i["runtime_status"] for i in invariants).items())),
        "architectural_properties": sum(1 for i in invariants if i.get("is_architectural_property")),
        "ambiguous_locations": 0,
        "certification": "not_granted",
        "operational_runtime_verified": 0,
    }
    data = {
        "meta": {
            "document": "invariant_traceability_matrix_v1.2",
            "version": "1.2",
            "repo": "CatedralX",
            "generation_branch": "audit/invariant-traceability-v1-2",
            "evaluated_head": head,
            "artifact_commit": None,
            "source_artifact": str(SOURCE.relative_to(ROOT)),
            "source_sha256": sha256_bytes(source_bytes),
            "source_meta_v1_1": source.get("meta"),
            "snippet_sha_algorithm": "sha256(normalized), normalized = '\\n'.join(line.rstrip() for line in cited_lines)",
            "test_evidence": test_evidence,
            "test_run_manifest": manifest_metadata,
            "certification": "not_granted",
        },
        "invariants": invariants,
        "summary": summary,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, indent=2, ensure_ascii=False, sort_keys=False) + "\n"
    OUTPUT.write_text(text, encoding="utf-8")
    print(f"WROTE {OUTPUT.relative_to(ROOT)}")
    print(f"SHA256 {sha256_bytes(text.encode('utf-8'))}")
    print(json.dumps(summary, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
