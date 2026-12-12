"""Ownership, follow-up, audit logging, and post-resolution validation."""

from __future__ import annotations

import json
from typing import Any, Optional

from .db import get_db, utc_now


def record_audit_log(
    actor: str,
    actor_role: str,
    action_type: str,
    detail: dict[str, Any],
    conversation_id: Optional[str] = None,
    model_used: str = "",
    input_tokens: int = 0,
    output_tokens: int = 0,
    thought_tokens: int = 0,
    latency_ms: int = 0,
    estimated_cost_usd: float = 0.0,
) -> None:
    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO audit_logs
            (conversation_id, actor, actor_role, action_type, detail_json, model_used,
             input_tokens, output_tokens, thought_tokens, latency_ms, estimated_cost_usd, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                conversation_id,
                actor,
                actor_role,
                action_type,
                json.dumps(detail),
                model_used,
                input_tokens,
                output_tokens,
                thought_tokens,
                latency_ms,
                estimated_cost_usd,
                utc_now(),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def create_follow_up(
    target_role: str,
    message: str,
    ticket_id: Optional[str] = None,
    prd_id: Optional[str] = None,
) -> dict[str, Any]:
    now = utc_now()
    conn = get_db()
    try:
        cur = conn.execute(
            """
            INSERT INTO follow_ups (ticket_id, prd_id, target_role, message, status, created_at)
            VALUES (?, ?, ?, ?, 'open', ?)
            """,
            (ticket_id, prd_id, target_role, message, now),
        )
        conn.commit()
        return {
            "id": cur.lastrowid,
            "ticket_id": ticket_id,
            "prd_id": prd_id,
            "target_role": target_role,
            "message": message,
            "status": "open",
            "created_at": now,
        }
    finally:
        conn.close()


def resolve_follow_ups_for(ticket_id: Optional[str] = None, prd_id: Optional[str] = None) -> int:
    now = utc_now()
    conn = get_db()
    try:
        if ticket_id:
            cur = conn.execute(
                "UPDATE follow_ups SET status = 'resolved', resolved_at = ? WHERE ticket_id = ? AND status = 'open'",
                (now, ticket_id),
            )
        elif prd_id:
            cur = conn.execute(
                "UPDATE follow_ups SET status = 'resolved', resolved_at = ? WHERE prd_id = ? AND status = 'open'",
                (now, prd_id),
            )
        else:
            return 0
        conn.commit()
        return cur.rowcount
    finally:
        conn.close()
