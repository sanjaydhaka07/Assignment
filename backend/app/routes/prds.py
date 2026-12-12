"""Versioned PRD, claim history, conflict resolution, and stakeholder approval endpoints."""

from __future__ import annotations

import json
import uuid
from fastapi import APIRouter, HTTPException

from ..db import get_db, utc_now
from ..followup import create_follow_up, record_audit_log, resolve_follow_ups_for
from ..knowledge import add_knowledge_entry
from ..models import PRDApprovalRequest, ResolveConflictRequest
from ..rbac import require_permission

router = APIRouter(prefix="/api/prds", tags=["prds"])


@router.get("")
def list_prds():
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM prds ORDER BY updated_at DESC").fetchall()
        prds = []
        for r in rows:
            p = dict(r)
            p["alternatives"] = json.loads(p.pop("alternatives_json", "[]"))
            p["edge_cases"] = json.loads(p.pop("edge_cases_json", "[]"))
            p["acceptance_criteria"] = json.loads(p.pop("acceptance_criteria_json", "[]"))
            p["success_metrics"] = json.loads(p.pop("success_metrics_json", "[]"))
            claims = conn.execute(
                "SELECT * FROM prd_claims WHERE prd_id = ? ORDER BY id ASC",
                (p["id"],),
            ).fetchall()
            conflicts = conn.execute(
                "SELECT * FROM prd_conflicts WHERE prd_id = ? ORDER BY id DESC",
                (p["id"],),
            ).fetchall()
            p["claims"] = [dict(c) for c in claims]
            p["conflicts"] = [dict(cf) for cf in conflicts]
            prds.append(p)
        return {"prds": prds}
    finally:
        conn.close()


@router.post("/{prd_id}/approve")
def approve_prd(prd_id: str, req: PRDApprovalRequest):
    require_permission(req.role, "prd:approve")
    now = utc_now()
    conn = get_db()
    try:
        prd = conn.execute("SELECT * FROM prds WHERE id = ?", (prd_id,)).fetchone()
        if not prd:
            raise HTTPException(status_code=404, detail="PRD not found")
        open_conflicts = conn.execute(
            "SELECT COUNT(*) AS cnt FROM prd_conflicts WHERE prd_id = ? AND status = 'open'",
            (prd_id,),
        ).fetchone()["cnt"]
        if open_conflicts > 0 and req.decision == "approved":
            raise HTTPException(
                status_code=409,
                detail="Cannot approve PRD while stakeholder conflicts remain unresolved.",
            )

        if req.decision == "approved":
            conn.execute(
                "UPDATE prds SET status = 'approved', approved_by = ?, approved_at = ?, updated_at = ? WHERE id = ?",
                (req.approver_name, now, now, prd_id),
            )
            conn.execute(
                "UPDATE prd_claims SET status = 'agreed' WHERE prd_id = ? AND status = 'proposed'",
                (prd_id,),
            )
            # Create actionable engineering ticket upon stakeholder approval
            ticket_id = f"TKT-{uuid.uuid4().hex[:6].upper()}"
            conn.execute(
                """
                INSERT INTO tickets
                (id, conversation_id, title, description, issue_type, status, priority, assignee_role,
                 investigation_summary, created_by, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'new_feature', 'in_progress', 'high', 'engineer', ?, ?, ?, ?)
                """,
                (
                    ticket_id,
                    prd["conversation_id"],
                    f"Implement {prd['title']} ({prd['id']} v{prd['version']})",
                    prd["proposed_solution"],
                    f"Approved by {req.approver_name}. Acceptance criteria: {prd['acceptance_criteria_json']}",
                    req.approver_name,
                    now,
                    now,
                ),
            )
            conn.commit()
            resolve_follow_ups_for(prd_id=prd_id)
            create_follow_up(
                target_role="engineer",
                message=f"Implement approved {prd_id} v{prd['version']} via {ticket_id}.",
                ticket_id=ticket_id,
                prd_id=prd_id,
            )
            add_knowledge_entry(
                doc_type="historical_prd",
                title=f"Approved PRD {prd_id}: {prd['title']}",
                content=f"Feature Key: {prd['feature_key']}\nProblem: {prd['problem_statement']}\nSolution: {prd['proposed_solution']}",
                tags=f"prd,{prd['feature_key']},approved",
                source=f"prd_approval:{req.approver_name}",
            )
            result = {"prd_id": prd_id, "status": "approved", "created_ticket_id": ticket_id}
        else:
            conn.execute(
                "UPDATE prds SET status = 'draft', updated_at = ? WHERE id = ?",
                (now, prd_id),
            )
            conn.commit()
            create_follow_up(
                target_role="reporter",
                message=f"PRD {prd_id} changes requested by {req.approver_name}: {req.comment}",
                prd_id=prd_id,
            )
            result = {"prd_id": prd_id, "status": "draft"}
    finally:
        conn.close()

    record_audit_log(
        actor=req.approver_name,
        actor_role=req.role,
        action_type=f"prd_{req.decision}",
        detail={"prd_id": prd_id, "comment": req.comment},
        conversation_id=prd["conversation_id"],
    )
    return result


@router.post("/{prd_id}/conflicts/{conflict_id}/resolve")
def resolve_conflict(prd_id: str, conflict_id: int, req: ResolveConflictRequest):
    require_permission(req.role, "prd:resolve_conflict")
    now = utc_now()
    conn = get_db()
    try:
        conflict = conn.execute(
            "SELECT * FROM prd_conflicts WHERE id = ? AND prd_id = ?",
            (conflict_id, prd_id),
        ).fetchone()
        if not conflict:
            raise HTTPException(status_code=404, detail="Conflict not found")
        if conflict["status"] == "resolved":
            raise HTTPException(status_code=400, detail="Conflict is already resolved")

        claim_a = conflict["claim_a_id"]
        claim_b = conflict["claim_b_id"]
        if req.winning_claim_id == claim_a:
            conn.execute("UPDATE prd_claims SET status = 'agreed' WHERE id = ?", (claim_a,))
            conn.execute("UPDATE prd_claims SET status = 'superseded' WHERE id = ?", (claim_b,))
        elif req.winning_claim_id == claim_b:
            conn.execute("UPDATE prd_claims SET status = 'superseded' WHERE id = ?", (claim_a,))
            conn.execute("UPDATE prd_claims SET status = 'agreed' WHERE id = ?", (claim_b,))
        else:
            # Custom compromise resolution
            conn.execute("UPDATE prd_claims SET status = 'superseded' WHERE id IN (?, ?)", (claim_a, claim_b))
            conn.execute(
                """
                INSERT INTO prd_claims (prd_id, topic, claim_text, author, author_role, status, created_at)
                VALUES (?, ?, ?, ?, ?, 'agreed', ?)
                """,
                (prd_id, conflict["topic"], req.resolution_note, req.resolver_name, req.role, now),
            )

        conn.execute(
            """
            UPDATE prd_conflicts
            SET status = 'resolved', resolution_note = ?, resolved_by = ?, resolved_at = ?
            WHERE id = ?
            """,
            (req.resolution_note, req.resolver_name, now, conflict_id),
        )
        remaining = conn.execute(
            "SELECT COUNT(*) AS cnt FROM prd_conflicts WHERE prd_id = ? AND status = 'open'",
            (prd_id,),
        ).fetchone()["cnt"]
        if remaining == 0:
            conn.execute(
                "UPDATE prds SET status = 'pending_approval', version = version + 1, updated_at = ? WHERE id = ?",
                (now, prd_id),
            )
        conn.commit()
    finally:
        conn.close()

    if remaining == 0:
        resolve_follow_ups_for(prd_id=prd_id)

    record_audit_log(
        actor=req.resolver_name,
        actor_role=req.role,
        action_type="prd_conflict_resolved",
        detail={
            "prd_id": prd_id,
            "conflict_id": conflict_id,
            "winning_claim_id": req.winning_claim_id,
            "resolution_note": req.resolution_note,
        },
    )
    return {"conflict_id": conflict_id, "status": "resolved", "remaining_conflicts": remaining}
