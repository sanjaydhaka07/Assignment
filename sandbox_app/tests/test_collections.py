"""Test suite for FinCollect Ops & Dialer sandbox application."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as sandbox_app


def test_collection_summary_excludes_non_settled_payments():
    """Dashboard total must match the reconciled settled ledger (45000.0), excluding REVERSED/FAILED."""
    summary = sandbox_app.get_collection_summary("2026-12-12")
    assert summary["ledger_total"] == 45000.0
    assert summary["total_collected"] == 45000.0, (
        f"Expected settled total 45000.0, got {summary['total_collected']} "
        "(check whether REVERSED/FAILED payments are filtered out)"
    )


def test_collection_summary_branch_filter():
    summary = sandbox_app.get_collection_summary("2026-12-12", branch="MUMBAI_WEST")
    assert summary["total_collected"] == 45000.0


def test_calling_blocked_after_7pm():
    res = sandbox_app.can_place_call("cust_1042", local_hour=19)
    assert res["allowed"] is False
    assert res["reason"] == "COMPLIANCE_WINDOW_19_00"


def test_calling_allowed_during_window():
    res = sandbox_app.can_place_call("cust_1042", local_hour=14)
    assert res["allowed"] is True


def test_dialer_queue_returns_overdue_loans():
    queue = sandbox_app.get_dialer_queue("agent_07")
    assert len(queue) == 2
    assert queue[0]["loan_id"] == "loan_201"


def test_whatsapp_respects_opt_in():
    blocked = sandbox_app.send_whatsapp_reminder("cust_1043", "payment_due_v2")
    assert blocked["sent"] is False
    assert blocked["reason"] == "WHATSAPP_OPT_IN_REQUIRED"

    sent = sandbox_app.send_whatsapp_reminder("cust_1041", "payment_due_v2")
    assert sent["sent"] is True


def test_settlement_discount_bounds():
    assert sandbox_app.calculate_settlement_discount(10000.0, 15) == 0.0
    assert sandbox_app.calculate_settlement_discount(10000.0, 45, "VIP") == 1500.0
    assert sandbox_app.calculate_settlement_discount(100000.0, 60, "VIP") == 5000.0
