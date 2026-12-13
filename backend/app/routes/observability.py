"""Observability, audit logs, follow-ups, knowledge base, feedback, and sandbox reset endpoints."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from fastapi import APIRouter, HTTPException

from ..config import ROOT_DIR, SANDBOX_DIR
from ..db import get_db, utc_now
from ..followup import record_audit_log
from ..knowledge import add_knowledge_entry
from ..models import FeedbackRequest, KnowledgeDocRequest
from ..rbac import require_permission

router = APIRouter(prefix="/api", tags=["observability"])


@router.get("/observability")
def get_observability(limit: int = 80):
    conn = get_db()
    try:
        logs = conn.execute(
            "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        totals = conn.execute(
            """
            SELECT
                COUNT(*) AS total_events,
                COALESCE(SUM(input_tokens), 0) AS total_input_tokens,
                COALESCE(SUM(output_tokens), 0) AS total_output_tokens,
                COALESCE(SUM(thought_tokens), 0) AS total_thought_tokens,
                COALESCE(AVG(NULLIF(latency_ms, 0)), 0) AS avg_latency_ms,
                COALESCE(SUM(estimated_cost_usd), 0.0) AS total_cost_usd
            FROM audit_logs
            """
        ).fetchone()
        parsed_logs = []
        for row in logs:
            item = dict(row)
            item["detail"] = json.loads(item.pop("detail_json", "{}"))
            parsed_logs.append(item)
        return {"summary": dict(totals), "logs": parsed_logs}
    finally:
        conn.close()


@router.get("/follow-ups")
def list_follow_ups():
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM follow_ups ORDER BY id DESC").fetchall()
        return {"follow_ups": [dict(r) for r in rows]}
    finally:
        conn.close()


@router.post("/follow-ups/{follow_up_id}/resolve")
def resolve_follow_up(follow_up_id: int, user_name: str = "pm_user", role: str = "stakeholder"):
    require_permission(role, "followup:resolve")
    now = utc_now()
    conn = get_db()
    try:
        cur = conn.execute(
            "UPDATE follow_ups SET status = 'resolved', resolved_at = ? WHERE id = ?",
            (now, follow_up_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Follow-up not found")
        conn.commit()
    finally:
        conn.close()
    record_audit_log(
        actor=user_name,
        actor_role=role,
        action_type="follow_up_resolved",
        detail={"follow_up_id": follow_up_id},
    )
    return {"id": follow_up_id, "status": "resolved"}


@router.get("/knowledge")
def list_knowledge():
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT * FROM knowledge_base WHERE is_active = 1 ORDER BY created_at DESC"
        ).fetchall()
        return {"entries": [dict(r) for r in rows]}
    finally:
        conn.close()


@router.post("/knowledge")
def create_knowledge_doc(req: KnowledgeDocRequest):
    require_permission(req.role, "kb:write")
    entry = add_knowledge_entry(
        doc_type=req.doc_type,
        title=req.title,
        content=req.content,
        tags=req.tags,
        source=f"manual:{req.user_name}",
    )
    record_audit_log(
        actor=req.user_name,
        actor_role=req.role,
        action_type="kb_entry_created",
        detail={"id": entry["id"], "doc_type": req.doc_type, "title": req.title},
    )
    return entry


@router.post("/feedback")
def submit_ai_feedback(req: FeedbackRequest):
    require_permission(req.role, "kb:feedback")
    entry = add_knowledge_entry(
        doc_type="human_feedback",
        title=req.title,
        content=req.correction,
        tags=req.tags,
        source=f"feedback:{req.user_name}",
    )
    record_audit_log(
        actor=req.user_name,
        actor_role=req.role,
        action_type="human_feedback_submitted",
        detail={"kb_id": entry["id"], "title": req.title},
        conversation_id=req.conversation_id,
    )
    return {"stored": True, "entry": entry}


@router.post("/sandbox/reset")
def reset_sandbox(user_name: str = "admin", role: str = "admin"):
    """Re-initialize sandbox.db and restore seeded sandbox_app bug/config for clean demo replays."""
    require_permission(role, "compliance:override")

    app_file = SANDBOX_DIR / "app.py"
    if app_file.exists():
        content = app_file.read_text(encoding="utf-8")
        content = re.sub(
            r"WHERE\s+p\.payment_date\s*=\s*\?.*?(?=\"\"\")",
            "WHERE p.payment_date = ?\n        ",
            content,
            count=1,
            flags=re.DOTALL,
        )
        app_file.write_text(content, encoding="utf-8")

    proc = subprocess.run(
        [sys.executable, str(SANDBOX_DIR / "init_sandbox_db.py")],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        timeout=15,
    )
    if proc.returncode != 0:
        raise HTTPException(status_code=500, detail=proc.stderr)
    record_audit_log(
        actor=user_name,
        actor_role=role,
        action_type="sandbox_db_reset",
        detail={"output": proc.stdout.strip()},
    )
    return {"reset": True, "message": "Sandbox DB & app.py restored to baseline.", "output": proc.stdout.strip()}
