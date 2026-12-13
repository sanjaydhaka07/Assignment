"""Ticket lifecycle, HITL Pull Request review, and post-resolution validation endpoints."""

from __future__ import annotations

import json
import subprocess
import sys
from fastapi import APIRouter, HTTPException

from ..config import ROOT_DIR, SANDBOX_DIR
from ..db import get_db, utc_now
from ..followup import create_follow_up, record_audit_log, resolve_follow_ups_for
from ..knowledge import add_knowledge_entry
from ..models import PRReviewRequest, TicketValidationRequest, UpdateTicketRequest
from ..rbac import require_permission
from ..tools import PATCH_STORE_DIR

router = APIRouter(prefix="/api", tags=["tickets-and-prs"])


@router.get("/tickets")
def list_tickets():
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM tickets ORDER BY updated_at DESC").fetchall()
        tickets = []
        for r in rows:
            t = dict(r)
            t["blockers"] = json.loads(t.pop("blockers_json", "[]"))
            tickets.append(t)
        return {"tickets": tickets}
    finally:
        conn.close()


@router.patch("/tickets/{ticket_id}")
def update_ticket(ticket_id: str, req: UpdateTicketRequest):
    require_permission(req.role, "ticket:update")
    now = utc_now()
    conn = get_db()
    try:
        existing = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Ticket not found")
        blockers = json.loads(existing["blockers_json"])
        if req.blocker_note:
            blockers.append({"note": req.blocker_note, "at": now, "by": req.user_name})
        new_status = req.status or existing["status"]
        conn.execute(
            "UPDATE tickets SET status = ?, blockers_json = ?, updated_at = ? WHERE id = ?",
            (new_status, json.dumps(blockers), now, ticket_id),
        )
        conn.commit()
    finally:
        conn.close()

    record_audit_log(
        actor=req.user_name,
        actor_role=req.role,
        action_type="ticket_updated",
        detail={"ticket_id": ticket_id, "status": new_status, "resolution_note": req.resolution_note},
    )
    return {"ticket_id": ticket_id, "status": new_status}


@router.post("/tickets/{ticket_id}/validate")
def validate_ticket_resolution(ticket_id: str, req: TicketValidationRequest):
    require_permission(req.role, "ticket:validate")
    now = utc_now()
    conn = get_db()
    try:
        existing = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Ticket not found")

        new_status = "closed" if req.validated else "reopened"
        conn.execute(
            """
            UPDATE tickets
            SET status = ?, validated_by_requester = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_status, 1 if req.validated else 0, now, ticket_id),
        )
        conn.commit()
    finally:
        conn.close()

    if req.validated:
        resolve_follow_ups_for(ticket_id=ticket_id)
    else:
        create_follow_up(
            target_role="engineer",
            message=f"Ticket {ticket_id} REOPENED by {req.user_name}: {req.feedback or 'Resolution did not solve the issue.'}",
            ticket_id=ticket_id,
        )

    record_audit_log(
        actor=req.user_name,
        actor_role=req.role,
        action_type="ticket_validation",
        detail={"ticket_id": ticket_id, "validated": req.validated, "feedback": req.feedback},
    )
    return {"ticket_id": ticket_id, "status": new_status, "validated": req.validated}


@router.get("/prs")
def list_pull_requests():
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM pull_requests ORDER BY created_at DESC").fetchall()
        return {"pull_requests": [dict(r) for r in rows]}
    finally:
        conn.close()


@router.post("/prs/{pr_id}/approve")
def approve_pull_request(pr_id: str, req: PRReviewRequest):
    require_permission(req.role, "pr:approve")
    conn = get_db()
    try:
        pr = conn.execute("SELECT * FROM pull_requests WHERE id = ?", (pr_id,)).fetchone()
        if not pr:
            raise HTTPException(status_code=404, detail="Pull Request not found")
        if pr["status"] != "pending_review":
            raise HTTPException(status_code=400, detail=f"PR is in '{pr['status']}' state and cannot be approved.")
    finally:
        conn.close()

    patch_file = PATCH_STORE_DIR / f"{pr_id}.json"
    if not patch_file.exists():
        raise HTTPException(status_code=409, detail="Patch payload missing on disk for this PR.")

    patch_payload = json.loads(patch_file.read_text(encoding="utf-8"))
    target = (SANDBOX_DIR / patch_payload["relative_path"]).resolve()
    current_text = target.read_text(encoding="utf-8")
    if patch_payload["target_snippet"] not in current_text:
        raise HTTPException(status_code=409, detail="Merge conflict: target snippet no longer matches file on disk.")

    patched_text = current_text.replace(patch_payload["target_snippet"], patch_payload["replacement_snippet"], 1)
    target.write_text(patched_text, encoding="utf-8")

    # Re-run pytest post-merge to confirm green build
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "sandbox_app/tests", "-v", "--tb=short"],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        timeout=30,
    )
    test_output = (proc.stdout + "\n" + proc.stderr).strip()
    if proc.returncode != 0:
        # Roll back immediately if post-merge check fails
        target.write_text(current_text, encoding="utf-8")
        raise HTTPException(status_code=409, detail=f"Post-merge tests failed, rolled back:\n{test_output}")

    now = utc_now()
    conn = get_db()
    linked_ticket_id = pr["ticket_id"]
    try:
        conn.execute(
            """
            UPDATE pull_requests
            SET status = 'approved_merged', reviewed_by = ?, review_comment = ?, test_output = ?, updated_at = ?
            WHERE id = ?
            """,
            (req.reviewer_name, req.comment, test_output, now, pr_id),
        )
        updated_rows = 0
        if linked_ticket_id:
            cur = conn.execute(
                "UPDATE tickets SET status = 'resolved_pending_validation', assignee_role = 'reporter', updated_at = ? WHERE id = ?",
                (now, linked_ticket_id),
            )
            updated_rows = cur.rowcount
        if updated_rows == 0:
            import uuid

            linked_ticket_id = f"TKT-{uuid.uuid4().hex[:6].upper()}"
            conn.execute(
                """
                INSERT INTO tickets
                (id, conversation_id, title, description, issue_type, status, priority, assignee_role,
                 investigation_summary, root_cause, created_by, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'bug', 'resolved_pending_validation', 'high', 'reporter', ?, ?, ?, ?, ?)
                """,
                (
                    linked_ticket_id,
                    pr["conversation_id"],
                    pr["title"],
                    pr["summary"],
                    f"Merged {pr_id} on branch {pr['branch_name']}.",
                    pr["summary"],
                    req.reviewer_name,
                    now,
                    now,
                ),
            )
            conn.execute("UPDATE pull_requests SET ticket_id = ? WHERE id = ?", (linked_ticket_id, pr_id))
        conn.commit()
    finally:
        conn.close()

    resolve_follow_ups_for(ticket_id=linked_ticket_id)
    create_follow_up(
        target_role="reporter",
        message=f"PR {pr_id} merged! Please validate whether ticket {linked_ticket_id} is resolved.",
        ticket_id=linked_ticket_id,
    )

    # Continuous learning: store resolved bug pattern in Knowledge Base
    add_knowledge_entry(
        doc_type="resolved_bug",
        title=f"Resolved via {pr_id}: {pr['title']}",
        content=f"Summary: {pr['summary']}\nDiff:\n{pr['diff_text']}",
        tags="resolved_bug,auto_learned,pr",
        source=f"pr_merge:{req.reviewer_name}",
    )

    record_audit_log(
        actor=req.reviewer_name,
        actor_role=req.role,
        action_type="pr_approved_merged",
        detail={"pr_id": pr_id, "ticket_id": pr["ticket_id"], "comment": req.comment},
        conversation_id=pr["conversation_id"],
    )
    return {"pr_id": pr_id, "status": "approved_merged", "test_output": test_output}


@router.post("/prs/{pr_id}/reject")
def reject_pull_request(pr_id: str, req: PRReviewRequest):
    require_permission(req.role, "pr:reject")
    now = utc_now()
    conn = get_db()
    try:
        pr = conn.execute("SELECT * FROM pull_requests WHERE id = ?", (pr_id,)).fetchone()
        if not pr:
            raise HTTPException(status_code=404, detail="Pull Request not found")
        conn.execute(
            "UPDATE pull_requests SET status = 'rejected', reviewed_by = ?, review_comment = ?, updated_at = ? WHERE id = ?",
            (req.reviewer_name, req.comment, now, pr_id),
        )
        if pr["ticket_id"]:
            conn.execute(
                "UPDATE tickets SET status = 'escalated', assignee_role = 'engineer', escalation_reason = ?, updated_at = ? WHERE id = ?",
                (f"PR {pr_id} rejected: {req.comment}", now, pr["ticket_id"]),
            )
        conn.commit()
    finally:
        conn.close()

    add_knowledge_entry(
        doc_type="human_feedback",
        title=f"Rejected PR {pr_id}: {pr['title']}",
        content=f"Reviewer ({req.reviewer_name}) rejected fix: {req.comment}\nRejected Diff:\n{pr['diff_text']}",
        tags="human_feedback,rejected_pr,learning",
        source=f"pr_reject:{req.reviewer_name}",
    )
    record_audit_log(
        actor=req.reviewer_name,
        actor_role=req.role,
        action_type="pr_rejected",
        detail={"pr_id": pr_id, "comment": req.comment},
        conversation_id=pr["conversation_id"],
    )
    return {"pr_id": pr_id, "status": "rejected"}
