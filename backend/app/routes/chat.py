"""Conversation and autonomous agent chat endpoints."""

from __future__ import annotations

import json
import uuid
from fastapi import APIRouter, HTTPException

from ..agent import run_agent_turn
from ..db import get_db, utc_now
from ..followup import record_audit_log
from ..models import CreateConversationRequest, SendMessageRequest
from ..rbac import require_permission
from ..tools import PATCH_STORE_DIR

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


@router.get("")
def list_conversations():
    conn = get_db()
    try:
        rows = conn.execute(
            """
            SELECT id, title, created_by, role, status, current_classification,
                   classification_confidence, workflow_stage, total_tokens, total_cost_usd,
                   created_at, updated_at
            FROM conversations
            ORDER BY updated_at DESC
            """
        ).fetchall()
        return {"conversations": [dict(r) for r in rows]}
    finally:
        conn.close()


@router.post("")
def create_conversation(req: CreateConversationRequest):
    require_permission(req.role, "chat:create")
    conv_id = f"CONV-{uuid.uuid4().hex[:8].upper()}"
    now = utc_now()
    title = req.title or f"Session {conv_id}"
    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO conversations
            (id, title, created_by, role, status, current_classification, classification_confidence,
             classification_reason, workflow_stage, steps_json, ui_messages_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'active', 'unclassified', 0.0, '', 'intake', '[]', '[]', ?, ?)
            """,
            (conv_id, title, req.user_name, req.role, now, now),
        )
        conn.commit()
    finally:
        conn.close()

    record_audit_log(
        actor=req.user_name,
        actor_role=req.role,
        action_type="conversation_created",
        detail={"title": title},
        conversation_id=conv_id,
    )
    return {"id": conv_id, "title": title, "created_at": now}


@router.get("/{conversation_id}")
def get_conversation(conversation_id: str):
    conn = get_db()
    try:
        conv = conn.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        cls_history = conn.execute(
            "SELECT * FROM classification_history WHERE conversation_id = ? ORDER BY id ASC",
            (conversation_id,),
        ).fetchall()
        tickets = conn.execute(
            "SELECT * FROM tickets WHERE conversation_id = ? ORDER BY created_at DESC",
            (conversation_id,),
        ).fetchall()
        prds = conn.execute(
            "SELECT * FROM prds WHERE conversation_id = ? ORDER BY updated_at DESC",
            (conversation_id,),
        ).fetchall()
        prs = conn.execute(
            "SELECT * FROM pull_requests WHERE conversation_id = ? ORDER BY created_at DESC",
            (conversation_id,),
        ).fetchall()

        data = dict(conv)
        data["ui_messages"] = json.loads(data.pop("ui_messages_json", "[]"))
        data.pop("steps_json", None)
        data["classification_history"] = [dict(c) for c in cls_history]
        data["tickets"] = [dict(t) for t in tickets]
        data["prds"] = [dict(p) for p in prds]
        data["pull_requests"] = [dict(pr) for pr in prs]
        return data
    finally:
        conn.close()


@router.post("/{conversation_id}/messages")
def send_message(conversation_id: str, req: SendMessageRequest):
    require_permission(req.role, "chat:create")
    conn = get_db()
    try:
        conv = conn.execute("SELECT id, title FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")
        if conv["title"].startswith("Session CONV-"):
            short_title = req.message.strip().splitlines()[0][:56]
            conn.execute("UPDATE conversations SET title = ? WHERE id = ?", (short_title, conversation_id))
            conn.commit()
    finally:
        conn.close()

    try:
        result = run_agent_turn(
            conversation_id=conversation_id,
            user_message=req.message,
            user_name=req.user_name,
            role=req.role,
        )
        return result
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Agent execution error: {exc}") from exc


@router.delete("/{conversation_id}")
def delete_conversation(conversation_id: str, user_name: str = "ops_user", role: str = "reporter"):
    require_permission(role, "chat:create")
    conn = get_db()
    pr_ids: list[str] = []
    try:
        conv = conn.execute("SELECT id FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
        if not conv:
            raise HTTPException(status_code=404, detail="Conversation not found")

        prd_ids = [
            r["id"]
            for r in conn.execute("SELECT id FROM prds WHERE conversation_id = ?", (conversation_id,)).fetchall()
        ]
        ticket_ids = [
            r["id"]
            for r in conn.execute("SELECT id FROM tickets WHERE conversation_id = ?", (conversation_id,)).fetchall()
        ]
        pr_ids = [
            r["id"]
            for r in conn.execute("SELECT id FROM pull_requests WHERE conversation_id = ?", (conversation_id,)).fetchall()
        ]

        for pid in prd_ids:
            conn.execute("DELETE FROM follow_ups WHERE prd_id = ?", (pid,))
            conn.execute("DELETE FROM prd_conflicts WHERE prd_id = ?", (pid,))
            conn.execute("DELETE FROM prd_claims WHERE prd_id = ?", (pid,))
        for tid in ticket_ids:
            conn.execute("DELETE FROM follow_ups WHERE ticket_id = ?", (tid,))

        conn.execute("DELETE FROM pull_requests WHERE conversation_id = ?", (conversation_id,))
        conn.execute("DELETE FROM prds WHERE conversation_id = ?", (conversation_id,))
        conn.execute("DELETE FROM tickets WHERE conversation_id = ?", (conversation_id,))
        conn.execute("DELETE FROM classification_history WHERE conversation_id = ?", (conversation_id,))
        conn.execute("DELETE FROM audit_logs WHERE conversation_id = ?", (conversation_id,))
        conn.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
        conn.commit()
    finally:
        conn.close()

    for pr_id in pr_ids:
        patch_file = PATCH_STORE_DIR / f"{pr_id}.json"
        if patch_file.exists():
            patch_file.unlink()

    record_audit_log(
        actor=user_name,
        actor_role=role,
        action_type="conversation_deleted",
        detail={"deleted_conversation_id": conversation_id},
    )
    return {"deleted": True, "id": conversation_id}
