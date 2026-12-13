"""FinCollect Ops & Dialer — Sandbox Target Application.

This module represents the production backend being monitored and maintained
by the Autonomous AI Product & Engineering Agent.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Optional

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "sandbox.db"
CONFIG_PATH = BASE_DIR / "config.json"


def load_config() -> dict[str, Any]:
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_collection_summary(payment_date: str, branch: Optional[str] = None) -> dict[str, Any]:
    """Return total collection metrics for a given date.

    Expected: Only SETTLED payments should be included in `total_collected`,
    matching the reconciled ledger (`daily_settlements`).
    """
    conn = get_connection()
    try:
        # Aggregate payments for the requested date
        query = """
            SELECT
                COUNT(p.id) AS payment_count,
                COALESCE(SUM(p.amount), 0.0) AS total_collected
            FROM payments p
            JOIN loans l ON l.id = p.loan_id
            WHERE p.payment_date = ? AND p.status = 'SETTLED'
        """
        params: list[Any] = [payment_date]
        if branch:
            query += " AND l.branch = ?"
            params.append(branch)

        row = conn.execute(query, params).fetchone()
        settlement_row = conn.execute(
            "SELECT COALESCE(SUM(settled_amount), 0.0) AS ledger_total FROM daily_settlements WHERE settlement_date = ?",
            (payment_date,),
        ).fetchone()

        return {
            "payment_date": payment_date,
            "branch": branch or "ALL",
            "payment_count": row["payment_count"],
            "total_collected": float(row["total_collected"]),
            "ledger_total": float(settlement_row["ledger_total"]),
        }
    finally:
        conn.close()


def can_place_call(customer_id: str, local_hour: int) -> dict[str, Any]:
    """Check whether an outbound collection call is permitted right now."""
    cfg = load_config()
    if cfg.get("enforce_compliance_window", True):
        start_h = int(cfg.get("calling_window_start_hour", 8))
        end_h = int(cfg.get("calling_window_end_hour", 19))
        if local_hour < start_h or local_hour >= end_h:
            return {
                "allowed": False,
                "customer_id": customer_id,
                "reason": "COMPLIANCE_WINDOW_19_00",
                "policy": cfg.get("compliance_policy_ref", "BR-001"),
                "message": f"Outbound calls are blocked outside {start_h:02d}:00-{end_h:02d}:00 local time.",
            }

    conn = get_connection()
    try:
        cust = conn.execute(
            "SELECT id, dnd_enabled FROM customers WHERE id = ?",
            (customer_id,),
        ).fetchone()
        if not cust:
            return {"allowed": False, "customer_id": customer_id, "reason": "CUSTOMER_NOT_FOUND"}
        if cust["dnd_enabled"]:
            return {"allowed": False, "customer_id": customer_id, "reason": "CUSTOMER_DND_ACTIVE"}
        return {"allowed": True, "customer_id": customer_id, "reason": "OK"}
    finally:
        conn.close()


def get_dialer_queue(agent_id: str, limit: int = 20) -> list[dict[str, Any]]:
    """Fetch prioritized overdue loans assigned to an agent."""
    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT l.id AS loan_id, l.customer_id, c.name AS customer_name,
                   l.overdue_days, l.outstanding_amount, l.branch
            FROM loans l
            JOIN customers c ON c.id = l.customer_id
            WHERE l.assigned_agent_id = ? AND l.status = 'OVERDUE'
            ORDER BY l.overdue_days DESC, l.outstanding_amount DESC
            LIMIT ?
            """,
            (agent_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def send_whatsapp_reminder(customer_id: str, template_name: str) -> dict[str, Any]:
    """Validate consent and dispatch an async WhatsApp payment reminder."""
    conn = get_connection()
    try:
        cust = conn.execute(
            "SELECT id, whatsapp_opt_in FROM customers WHERE id = ?",
            (customer_id,),
        ).fetchone()
        if not cust:
            return {"sent": False, "reason": "CUSTOMER_NOT_FOUND"}
        if not cust["whatsapp_opt_in"]:
            return {"sent": False, "reason": "WHATSAPP_OPT_IN_REQUIRED"}
        return {"sent": True, "customer_id": customer_id, "template": template_name}
    finally:
        conn.close()


def calculate_settlement_discount(principal: float, days_overdue: int, tier: str = "STANDARD") -> float:
    """Compute eligible settlement waiver amount with policy bounds."""
    if principal < 0 or days_overdue < 0:
        raise ValueError("principal and days_overdue must be non-negative")
    if days_overdue < 30:
        return 0.0
    rate = 0.15 if tier.upper() == "VIP" else 0.08
    discount = round(principal * rate, 2)
    return min(discount, 5000.0)
