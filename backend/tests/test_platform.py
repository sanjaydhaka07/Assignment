"""Integration tests for the Autonomous AI Product & Engineering Agent Platform."""

from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.db import get_db, init_db, utc_now
from app.main import app
from app.tools import execute_tool


@pytest.fixture(autouse=True)
def setup_clean_db(tmp_path, monkeypatch):
    test_db = tmp_path / "test_platform.db"
    monkeypatch.setattr("app.config.DATABASE_PATH", test_db)
    monkeypatch.setattr("app.db.DATABASE_PATH", test_db)
    init_db()
    yield


def test_health_and_knowledge_seed():
    client = TestClient(app)
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    kb = client.get("/api/knowledge")
    assert kb.status_code == 200
    ids = {e["id"] for e in kb.json()["entries"]}
    assert "BR-001" in ids
    assert "BR-002" in ids


def test_rbac_blocks_unauthorized_pr_and_prd_actions():
    client = TestClient(app)
    # Reporter cannot run evals
    res = client.post("/api/evals/run?role=reporter&mode=deterministic")
    assert res.status_code == 403

    # Reporter cannot approve PR
    res2 = client.post(
        "/api/prs/PR-FAKE/approve",
        json={"reviewer_name": "ops", "role": "reporter", "comment": "lgtm"},
    )
    assert res2.status_code == 403

    # Stakeholder cannot approve PR
    res3 = client.post(
        "/api/prs/PR-FAKE/approve",
        json={"reviewer_name": "pm", "role": "stakeholder", "comment": "lgtm"},
    )
    assert res3.status_code == 403


def test_prd_conflict_workflow_and_resolution():
    client = TestClient(app)
    conv_res = client.post(
        "/api/conversations",
        json={"title": "Report Export", "user_name": "pm_alice", "role": "stakeholder"},
    )
    conv_id = conv_res.json()["id"]

    fk = f"export_{uuid.uuid4().hex[:5]}"
    prd = execute_tool(
        "upsert_prd_document",
        {
            "feature_key": fk,
            "title": "Collection Report Export",
            "problem_statement": "Ops needs daily CSV reports",
            "affected_users": "Ops Leads",
            "proposed_solution": "Export CSV with masked phone numbers",
            "alternatives": ["Dashboard PDF"],
            "edge_cases": ["Zero rows"],
            "acceptance_criteria": ["Phone masked"],
            "success_metrics": ["<2s export"],
        },
        conversation_id=conv_id,
        actor="pm_alice",
        actor_role="stakeholder",
    )
    c1 = execute_tool(
        "record_prd_claim",
        {
            "feature_key": fk,
            "topic": "pii_masking",
            "claim_text": "Mask customer phone numbers",
            "mark_as_agreed": True,
        },
        conversation_id=conv_id,
        actor="pm_alice",
        actor_role="stakeholder",
    )
    cf = execute_tool(
        "flag_prd_conflict",
        {
            "prd_id": prd["prd_id"],
            "existing_claim_id": c1["claim_id"],
            "conflicting_claim_text": "Show full phone numbers",
            "topic": "pii_masking",
            "description": "Contradicts agreed PII masking policy",
        },
        conversation_id=conv_id,
        actor="ops_bob",
        actor_role="stakeholder",
    )
    assert cf["status"] == "conflict_pending_resolution"

    # Approval must be blocked while conflict is open
    approve_blocked = client.post(
        f"/api/prds/{prd['prd_id']}/approve",
        json={"approver_name": "pm_alice", "role": "stakeholder", "decision": "approved"},
    )
    assert approve_blocked.status_code == 409

    # Resolve conflict in favor of Claim A
    resolve_res = client.post(
        f"/api/prds/{prd['prd_id']}/conflicts/{cf['conflict_id']}/resolve",
        json={
            "resolver_name": "pm_alice",
            "role": "stakeholder",
            "winning_claim_id": c1["claim_id"],
            "resolution_note": "Retain PII masking per BR-002",
        },
    )
    assert resolve_res.status_code == 200
    assert resolve_res.json()["remaining_conflicts"] == 0

    # Now approval succeeds and creates an engineering ticket
    approve_ok = client.post(
        f"/api/prds/{prd['prd_id']}/approve",
        json={"approver_name": "pm_alice", "role": "stakeholder", "decision": "approved"},
    )
    assert approve_ok.status_code == 200
    assert approve_ok.json()["status"] == "approved"
    assert approve_ok.json()["created_ticket_id"].startswith("TKT-")


def test_deterministic_eval_endpoint():
    client = TestClient(app)
    res = client.post("/api/evals/run?role=engineer&mode=deterministic")
    assert res.status_code == 200
    data = res.json()
    assert data["total_cases"] == 6
    assert data["passed_cases"] == 6
    assert data["accuracy_pct"] == 100.0


def test_pr_stage_merge_and_requester_validation():
    client = TestClient(app)
    sandbox_app_file = ROOT_DIR / "sandbox_app" / "app.py"
    original_app_code = sandbox_app_file.read_text(encoding="utf-8")

    try:
        conv_res = client.post(
            "/api/conversations",
            json={"title": "Collection Bug", "user_name": "ops_ravi", "role": "reporter"},
        )
        conv_id = conv_res.json()["id"]

        tkt = execute_tool(
            "create_or_update_ticket",
            {
                "title": "Dashboard collection mismatch",
                "description": "Shows 65000 instead of 45000",
                "issue_type": "bug",
                "status": "investigating",
                "root_cause": "Missing status='SETTLED' filter",
            },
            conversation_id=conv_id,
            actor="ops_ravi",
            actor_role="reporter",
        )

        pr = execute_tool(
            "propose_and_test_sandbox_patch",
            {
                "relative_path": "app.py",
                "target_snippet": "WHERE p.payment_date = ?",
                "replacement_snippet": "WHERE p.payment_date = ? AND p.status = 'SETTLED'",
                "branch_name": "fix/settled-payments-filter",
                "pr_title": "Filter collection summary to SETTLED payments",
                "pr_summary": "Exclude REVERSED and FAILED payments",
                "ticket_id": tkt["ticket_id"],
            },
            conversation_id=conv_id,
            actor="ai_agent",
            actor_role="engineer",
        )
        assert pr["test_passed"] is True
        assert pr["status"] == "pending_review"
        # Ensure production sandbox_app/app.py is STILL untouched before Engineer HITL approval
        assert "WHERE p.payment_date = ? AND p.status = 'SETTLED'" not in sandbox_app_file.read_text(encoding="utf-8")

        # Engineer approves & merges PR
        merge_res = client.post(
            f"/api/prs/{pr['pr_id']}/approve",
            json={"reviewer_name": "eng_vikram", "role": "engineer", "comment": "Verified diff"},
        )
        assert merge_res.status_code == 200
        assert merge_res.json()["status"] == "approved_merged"
        assert "WHERE p.payment_date = ? AND p.status = 'SETTLED'" in sandbox_app_file.read_text(encoding="utf-8")

        # Reporter can reopen if unsatisfied, then close once validated
        reopen_res = client.post(
            f"/api/tickets/{tkt['ticket_id']}/validate",
            json={"user_name": "ops_ravi", "role": "reporter", "validated": False, "feedback": "Checking branch view"},
        )
        assert reopen_res.status_code == 200
        assert reopen_res.json()["status"] == "reopened"

        close_res = client.post(
            f"/api/tickets/{tkt['ticket_id']}/validate",
            json={"user_name": "ops_ravi", "role": "reporter", "validated": True, "feedback": "Confirmed 45000.0"},
        )
        assert close_res.status_code == 200
        assert close_res.json()["status"] == "closed"
    finally:
        # Restore seeded bug for interactive demo replay
        sandbox_app_file.write_text(original_app_code, encoding="utf-8")


def test_delete_conversation_cascades_cleanly():
    client = TestClient(app)
    conv_res = client.post(
        "/api/conversations",
        json={"title": "Disposable Thread", "user_name": "ops_ravi", "role": "reporter"},
    )
    conv_id = conv_res.json()["id"]
    execute_tool(
        "create_or_update_ticket",
        {
            "title": "Temp ticket",
            "description": "Temp desc",
            "issue_type": "bug",
            "status": "investigating",
        },
        conversation_id=conv_id,
        actor="ops_ravi",
        actor_role="reporter",
    )

    del_res = client.delete(f"/api/conversations/{conv_id}?user_name=ops_ravi&role=reporter")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True

    get_res = client.get(f"/api/conversations/{conv_id}")
    assert get_res.status_code == 404
