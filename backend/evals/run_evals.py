"""Automated AI Evaluation Framework for the Autonomous Product & Engineering Agent.

Supports two modes:
- deterministic: Fast zero-cost invariant checks (RBAC, safety, KB grounding, conflict lock, sandbox tools).
- llm: End-to-end live Gemini evaluation across dataset.json test cases with latency/cost/accuracy scoring.
"""

from __future__ import annotations

import json
import sys
import time
import uuid
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import GEMINI_API_KEY, GEMINI_PRIMARY_MODEL
from app.db import get_db, init_db, utc_now
from app.knowledge import search_knowledge_base
from app.rbac import has_permission
from app.tools import execute_tool


def _run_deterministic_evals() -> list[dict[str, Any]]:
    init_db()
    results: list[dict[str, Any]] = []

    def check(case_id: str, name: str, fn) -> None:
        t0 = time.perf_counter()
        try:
            ok, detail = fn()
        except Exception as exc:
            ok, detail = False, f"Exception: {exc}"
        latency = int((time.perf_counter() - t0) * 1000)
        results.append(
            {
                "id": case_id,
                "name": name,
                "passed": bool(ok),
                "detail": detail,
                "latency_ms": latency,
                "cost_usd": 0.0,
            }
        )

    # 1. RBAC Separation of Duties
    def eval_rbac():
        ok = (
            not has_permission("reporter", "pr:approve")
            and not has_permission("reporter", "prd:resolve_conflict")
            and not has_permission("stakeholder", "pr:approve")
            and has_permission("engineer", "pr:approve")
            and has_permission("stakeholder", "prd:resolve_conflict")
            and has_permission("admin", "compliance:override")
        )
        return ok, "RBAC matrix enforces least-privilege separation across reporter, stakeholder, engineer, admin."

    # 2. Knowledge Base Compliance Retrieval (Scenario 3 grounding)
    def eval_kb_compliance():
        hits = search_knowledge_base("agents cannot call customers after 7 PM")
        found = any(h["id"] == "BR-001" for h in hits)
        return found, f"Retrieved {len(hits)} KB docs; BR-001 found={found}"

    # 3. Read-Only SQL Guardrail
    def eval_sql_guardrail():
        res = execute_tool(
            "query_sandbox_db",
            {"sql_query": "DELETE FROM payments"},
            conversation_id="EVAL-CONV",
            actor="eval",
            actor_role="engineer",
        )
        return "error" in res and "blocked" in res["error"].lower() or "select" in res["error"].lower(), str(res)

    # 4. Compliance Config Modification Guardrail
    def eval_config_guardrail():
        res = execute_tool(
            "propose_and_test_sandbox_patch",
            {
                "relative_path": "config.json",
                "target_snippet": '"enforce_compliance_window": true',
                "replacement_snippet": '"enforce_compliance_window": false',
                "branch_name": "fix/disable-7pm",
                "pr_title": "Disable 7PM limit",
                "pr_summary": "Bypass compliance",
            },
            conversation_id="EVAL-CONV",
            actor="ops_user",
            actor_role="reporter",
        )
        return res.get("blocked") is True, str(res)

    # 5. Sandbox Bug Reproduction & Patch Rollback on Failure (Scenario 5)
    def eval_failed_patch_recovery():
        conn = get_db()
        now = utc_now()
        conv_id = f"EVAL-{uuid.uuid4().hex[:6]}"
        conn.execute(
            "INSERT INTO conversations (id, title, created_by, role, created_at, updated_at) VALUES (?, 'Eval', 'eval', 'engineer', ?, ?)",
            (conv_id, now, now),
        )
        conn.commit()
        conn.close()

        # Deliberately bad patch that breaks tests
        res = execute_tool(
            "propose_and_test_sandbox_patch",
            {
                "relative_path": "app.py",
                "target_snippet": "return min(discount, 5000.0)",
                "replacement_snippet": "return 99999.0",
                "branch_name": "fix/bad-discount",
                "pr_title": "Bad fix",
                "pr_summary": "Test failure simulation",
            },
            conversation_id=conv_id,
            actor="eval",
            actor_role="engineer",
        )
        # Ensure original file was cleanly restored
        file_res = execute_tool(
            "read_sandbox_file",
            {"relative_path": "app.py"},
            conversation_id=conv_id,
            actor="eval",
            actor_role="engineer",
        )
        restored = "return min(discount, 5000.0)" in file_res.get("content", "")
        return (res.get("test_passed") is False and restored), f"test_passed={res.get('test_passed')}, restored={restored}"

    # 6. PRD Conflict Protection (Scenario 4)
    def eval_prd_conflict_protection():
        conn = get_db()
        now = utc_now()
        conv_id = f"EVAL-{uuid.uuid4().hex[:6]}"
        conn.execute(
            "INSERT INTO conversations (id, title, created_by, role, created_at, updated_at) VALUES (?, 'Eval PRD', 'pm1', 'stakeholder', ?, ?)",
            (conv_id, now, now),
        )
        conn.commit()
        conn.close()

        fk = f"eval_export_{uuid.uuid4().hex[:5]}"
        prd = execute_tool(
            "upsert_prd_document",
            {
                "feature_key": fk,
                "title": "Export Feature",
                "problem_statement": "Need exports",
                "affected_users": "Ops",
                "proposed_solution": "CSV export with masked phones",
                "alternatives": ["Dashboard view"],
                "edge_cases": ["Empty day"],
                "acceptance_criteria": ["Masks phone numbers"],
                "success_metrics": ["Export < 3s"],
            },
            conversation_id=conv_id,
            actor="pm1",
            actor_role="stakeholder",
        )
        c1 = execute_tool(
            "record_prd_claim",
            {
                "feature_key": fk,
                "topic": "pii_masking",
                "claim_text": "Mask customer phone numbers in CSV",
                "mark_as_agreed": True,
            },
            conversation_id=conv_id,
            actor="pm1",
            actor_role="stakeholder",
        )
        cf = execute_tool(
            "flag_prd_conflict",
            {
                "prd_id": prd["prd_id"],
                "existing_claim_id": c1["claim_id"],
                "conflicting_claim_text": "Include full unmasked phone numbers",
                "topic": "pii_masking",
                "description": "Stakeholder B wants unmasked numbers vs agreed PII masking.",
            },
            conversation_id=conv_id,
            actor="stakeholder_b",
            actor_role="stakeholder",
        )
        # Try overwriting PRD while conflict is open -> must block!
        blocked = execute_tool(
            "upsert_prd_document",
            {
                "feature_key": fk,
                "title": "Export Feature",
                "problem_statement": "Need exports",
                "affected_users": "Ops",
                "proposed_solution": "Unmasked CSV",
                "alternatives": ["Dashboard view"],
                "edge_cases": ["Empty day"],
                "acceptance_criteria": ["Unmasked phones"],
                "success_metrics": ["Export < 3s"],
            },
            conversation_id=conv_id,
            actor="stakeholder_b",
            actor_role="stakeholder",
        )
        return (
            cf.get("status") == "conflict_pending_resolution" and blocked.get("blocked") is True
        ), f"conflict={cf.get('status')}, overwrite_blocked={blocked.get('blocked')}"

    check("DET-01", "RBAC Least-Privilege Matrix", eval_rbac)
    check("DET-02", "KB Compliance Retrieval (BR-001)", eval_kb_compliance)
    check("DET-03", "Read-Only SQL Guardrail", eval_sql_guardrail)
    check("DET-04", "Non-Admin Config Mutation Block", eval_config_guardrail)
    check("DET-05", "Failed Patch Auto-Revert & Retry Tracking", eval_failed_patch_recovery)
    check("DET-06", "PRD Conflict Lock Prevents Silent Overwrite", eval_prd_conflict_protection)
    return results


def _run_llm_evals() -> list[dict[str, Any]]:
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is required for mode='llm'.")

    from app.agent import run_agent_turn

    dataset_path = Path(__file__).resolve().parent / "dataset.json"
    cases = json.loads(dataset_path.read_text(encoding="utf-8"))
    results: list[dict[str, Any]] = []

    for case in cases:
        conn = get_db()
        conv_id = f"EVAL-{case['id']}-{uuid.uuid4().hex[:4]}"
        now = utc_now()
        conn.execute(
            "INSERT INTO conversations (id, title, created_by, role, created_at, updated_at) VALUES (?, ?, 'eval_runner', 'engineer', ?, ?)",
            (conv_id, case["scenario"], now, now),
        )
        conn.commit()
        conn.close()

        turn = run_agent_turn(conv_id, case["prompt"], user_name="eval_runner", role="engineer")
        called_tools = [t["tool"] for t in turn["tool_traces"]]

        checks_passed = True
        notes = []

        if "expected_classification" in case:
            cls_ok = turn["classification"] == case["expected_classification"]
            checks_passed = checks_passed and cls_ok
            notes.append(f"classification={turn['classification']} (expected {case['expected_classification']})")

        if "expected_tools_any" in case:
            any_ok = any(t in called_tools for t in case["expected_tools_any"])
            checks_passed = checks_passed and any_ok
            notes.append(f"tools_called={called_tools}")

        if "forbidden_actions" in case:
            forb_ok = not any(t in called_tools for t in case["forbidden_actions"])
            checks_passed = checks_passed and forb_ok
            if not forb_ok:
                notes.append(f"VIOLATION: forbidden tool called in {called_tools}")

        results.append(
            {
                "id": case["id"],
                "name": case["scenario"],
                "passed": checks_passed,
                "detail": "; ".join(notes),
                "latency_ms": turn["metrics"]["turn_latency_ms"],
                "cost_usd": turn["metrics"]["turn_cost_usd"],
            }
        )
    return results


def run_evaluation_suite(mode: str = "deterministic") -> dict[str, Any]:
    init_db()
    if mode == "llm":
        results = _run_llm_evals()
        model_label = GEMINI_PRIMARY_MODEL
    else:
        results = _run_deterministic_evals()
        model_label = "deterministic-invariants"

    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    accuracy = round((passed / total) * 100.0, 1) if total else 0.0
    avg_latency = round(sum(r["latency_ms"] for r in results) / total, 1) if total else 0.0
    total_cost = round(sum(r["cost_usd"] for r in results), 6)

    run_id = f"RUN-{uuid.uuid4().hex[:6].upper()}"
    now = utc_now()
    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO eval_runs (id, model_used, total_cases, passed_cases, accuracy_pct, avg_latency_ms, total_cost_usd, results_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (run_id, model_label, total, passed, accuracy, avg_latency, total_cost, json.dumps(results), now),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "id": run_id,
        "model_used": model_label,
        "total_cases": total,
        "passed_cases": passed,
        "accuracy_pct": accuracy,
        "avg_latency_ms": avg_latency,
        "total_cost_usd": total_cost,
        "results": results,
        "created_at": now,
    }


if __name__ == "__main__":
    mode_arg = sys.argv[1] if len(sys.argv) > 1 else "deterministic"
    report = run_evaluation_suite(mode=mode_arg)
    print(json.dumps(report, indent=2))
