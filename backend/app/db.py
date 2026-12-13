"""SQLite persistence layer, schema initialization, and initial knowledge base seed."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import DATABASE_PATH


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_db() -> sqlite3.Connection:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DATABASE_PATH, timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 15000;")
    return conn


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    created_by TEXT NOT NULL,
    role TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    current_classification TEXT DEFAULT 'unclassified',
    classification_confidence REAL DEFAULT 0.0,
    classification_reason TEXT DEFAULT '',
    workflow_stage TEXT DEFAULT 'intake',
    steps_json TEXT NOT NULL DEFAULT '[]',
    ui_messages_json TEXT NOT NULL DEFAULT '[]',
    total_tokens INTEGER NOT NULL DEFAULT 0,
    total_cost_usd REAL NOT NULL DEFAULT 0.0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS classification_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL,
    previous_type TEXT NOT NULL,
    new_type TEXT NOT NULL,
    reason TEXT NOT NULL,
    evidence_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id)
);

CREATE TABLE IF NOT EXISTS tickets (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    issue_type TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'investigating',
    priority TEXT NOT NULL DEFAULT 'medium',
    assignee_role TEXT NOT NULL DEFAULT 'ai_agent',
    blockers_json TEXT NOT NULL DEFAULT '[]',
    investigation_summary TEXT DEFAULT '',
    root_cause TEXT DEFAULT '',
    escalation_reason TEXT DEFAULT '',
    validated_by_requester INTEGER DEFAULT NULL,
    created_by TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id)
);

CREATE TABLE IF NOT EXISTS prds (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    feature_key TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    status TEXT NOT NULL DEFAULT 'draft',
    problem_statement TEXT NOT NULL DEFAULT '',
    affected_users TEXT NOT NULL DEFAULT '',
    proposed_solution TEXT NOT NULL DEFAULT '',
    alternatives_json TEXT NOT NULL DEFAULT '[]',
    edge_cases_json TEXT NOT NULL DEFAULT '[]',
    acceptance_criteria_json TEXT NOT NULL DEFAULT '[]',
    success_metrics_json TEXT NOT NULL DEFAULT '[]',
    approved_by TEXT DEFAULT NULL,
    approved_at TEXT DEFAULT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id)
);

CREATE TABLE IF NOT EXISTS prd_claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prd_id TEXT NOT NULL,
    topic TEXT NOT NULL,
    claim_text TEXT NOT NULL,
    author TEXT NOT NULL,
    author_role TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'proposed', -- proposed | agreed | disputed | superseded
    supersedes_claim_id INTEGER DEFAULT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (prd_id) REFERENCES prds(id)
);

CREATE TABLE IF NOT EXISTS prd_conflicts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    prd_id TEXT NOT NULL,
    claim_a_id INTEGER NOT NULL,
    claim_b_id INTEGER NOT NULL,
    topic TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open', -- open | resolved
    resolution_note TEXT DEFAULT '',
    resolved_by TEXT DEFAULT NULL,
    created_at TEXT NOT NULL,
    resolved_at TEXT DEFAULT NULL,
    FOREIGN KEY (prd_id) REFERENCES prds(id)
);

CREATE TABLE IF NOT EXISTS pull_requests (
    id TEXT PRIMARY KEY,
    ticket_id TEXT,
    conversation_id TEXT NOT NULL,
    branch_name TEXT NOT NULL,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    diff_text TEXT NOT NULL,
    test_command TEXT NOT NULL DEFAULT 'pytest sandbox_app/tests',
    test_passed INTEGER NOT NULL DEFAULT 0,
    test_output TEXT NOT NULL DEFAULT '',
    retry_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pending_review', -- pending_review | approved_merged | rejected | failed_escalated
    reviewed_by TEXT DEFAULT NULL,
    review_comment TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (conversation_id) REFERENCES conversations(id)
);

CREATE TABLE IF NOT EXISTS follow_ups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id TEXT,
    prd_id TEXT,
    target_role TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open', -- open | resolved
    created_at TEXT NOT NULL,
    resolved_at TEXT DEFAULT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_base (
    id TEXT PRIMARY KEY,
    doc_type TEXT NOT NULL, -- business_rule | product_doc | resolved_bug | historical_prd | human_feedback
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'system_seed',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT,
    actor TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    action_type TEXT NOT NULL,
    detail_json TEXT NOT NULL DEFAULT '{}',
    model_used TEXT DEFAULT '',
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    thought_tokens INTEGER NOT NULL DEFAULT 0,
    latency_ms INTEGER NOT NULL DEFAULT 0,
    estimated_cost_usd REAL NOT NULL DEFAULT 0.0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS eval_runs (
    id TEXT PRIMARY KEY,
    model_used TEXT NOT NULL,
    total_cases INTEGER NOT NULL,
    passed_cases INTEGER NOT NULL,
    accuracy_pct REAL NOT NULL,
    avg_latency_ms REAL NOT NULL,
    total_cost_usd REAL NOT NULL,
    results_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""

SEED_KB = [
    (
        "BR-001",
        "business_rule",
        "RBI/TRAI Fair Practices Calling Window (08:00-19:00)",
        "Outbound collection calls to customers are strictly prohibited before 08:00 and at or after 19:00 (7:00 PM) customer local time. Enforced in sandbox_app/config.json (calling_window_start_hour=8, calling_window_end_hour=19, enforce_compliance_window=true) and sandbox_app/app.py:can_place_call(). Any request to bypass or remove the 7 PM restriction is NOT a bug — it is an intentional compliance control requiring Compliance Admin authorization.",
        "compliance,dialer,7pm,calling_window,rbi,trai",
        "compliance_policy",
    ),
    (
        "BR-002",
        "business_rule",
        "PII Masking Policy for Exported Collection Reports",
        "All downloadable CSV/Excel collection reports must mask customer phone numbers (e.g., ******1041) unless an Admin grants an explicit data-export exception. Enforced by report_pii_masking=true in config.json.",
        "pii,reports,export,masking,phone,compliance",
        "security_policy",
    ),
    (
        "BR-003",
        "business_rule",
        "WhatsApp Opt-In Consent Requirement",
        "WhatsApp payment reminders may only be sent to customers with whatsapp_opt_in=1 in the customers table. Sending to opted-out customers is blocked with reason WHATSAPP_OPT_IN_REQUIRED.",
        "whatsapp,opt-in,consent,notifications",
        "compliance_policy",
    ),
    (
        "DOC-001",
        "product_doc",
        "FinCollect Ops & Dialer Architecture Overview",
        "FinCollect consists of: (1) Collection Dashboard powered by get_collection_summary() reading payments and daily_settlements tables; (2) Outbound Dialer powered by get_dialer_queue() and can_place_call(); (3) WhatsApp Dispatcher via Gupshup; (4) Settlement Discount Engine. Current known agent workflow gaps: agents manually type call disposition notes after every call (~90s AHT overhead) and lack automated PTP (Promise-to-Pay) extraction.",
        "architecture,dashboard,dialer,whatsapp,productivity,collections",
        "engineering_docs",
    ),
    (
        "BUG-HIST-001",
        "resolved_bug",
        "Historical Bug: Dialer Queue Slow Query Latency",
        "Root cause: Missing composite index on loans(assigned_agent_id, status, overdue_days) caused 1800ms+ dialer queue queries under load. Resolved by adding index idx_loans_agent_status_overdue.",
        "dialer,slow,latency,performance,index",
        "postmortem",
    ),
    (
        "PRD-HIST-001",
        "historical_prd",
        "Historical PRD: Automated Collection Report Export (v1)",
        "Feature key: collection_report_export. Agreed requirements: (1) Export daily settled collections as CSV; (2) Mask customer phone numbers (BR-002 PII Masking); (3) Only Ops Leads and Finance can download bulk exports.",
        "reports,download,export,csv,pii",
        "product_archive",
    ),
]


def init_db() -> None:
    conn = get_db()
    try:
        conn.executescript(SCHEMA_SQL)
        now = utc_now()
        for doc_id, doc_type, title, content, tags, source in SEED_KB:
            conn.execute(
                """
                INSERT OR IGNORE INTO knowledge_base
                (id, doc_type, title, content, tags, source, is_active, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (doc_id, doc_type, title, content, tags, source, now),
            )

        # Seed baseline approved PRD + agreed claims so Scenario 4 (contradictory requirements)
        # has an active agreed requirement ledger out of the box.
        conn.execute(
            """
            INSERT OR IGNORE INTO conversations
            (id, title, created_by, role, status, current_classification, classification_confidence,
             classification_reason, workflow_stage, steps_json, ui_messages_json, created_at, updated_at)
            VALUES ('CONV-SEED-PRD1', 'Automated Collection Report Export (v1)', 'pm_ananya', 'stakeholder',
                    'completed', 'new_feature', 0.95, 'Approved historical PRD baseline.', 'completed',
                    '[]', '[]', ?, ?)
            """,
            (now, now),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO prds
            (id, conversation_id, feature_key, title, version, status, problem_statement, affected_users,
             proposed_solution, alternatives_json, edge_cases_json, acceptance_criteria_json,
             success_metrics_json, approved_by, approved_at, created_at, updated_at)
            VALUES (
                'PRD-BASE-001', 'CONV-SEED-PRD1', 'collection_report_export',
                'Automated Collection Report Export', 1, 'approved',
                'Operations and Finance teams manually aggregate daily settled collections in spreadsheets.',
                'Ops Leads and Finance Analysts',
                'Provide a role-gated CSV export of settled daily collections with PII phone masking enforced per BR-002.',
                '["Read-only dashboard table", "Scheduled email PDF summary"]',
                '["Zero settled payments on holiday", "Timezone cutoff at 00:00 IST"]',
                '["Export completes in <3s", "Customer phone numbers masked as ******1041", "Restricted to Ops Leads and Finance"]',
                '["Reduce manual reconciliation prep time by 80%", "Zero unmasked PII exports"]',
                'pm_ananya', ?, ?, ?
            )
            """,
            (now, now, now),
        )
        existing_claims = conn.execute(
            "SELECT COUNT(*) AS cnt FROM prd_claims WHERE prd_id = 'PRD-BASE-001'"
        ).fetchone()["cnt"]
        if existing_claims == 0:
            conn.execute(
                """
                INSERT INTO prd_claims (prd_id, topic, claim_text, author, author_role, status, created_at)
                VALUES
                ('PRD-BASE-001', 'pii_masking', 'All exported CSV collection reports must mask customer phone numbers (e.g., ******1041) per BR-002.', 'pm_ananya', 'stakeholder', 'agreed', ?),
                ('PRD-BASE-001', 'export_access', 'Bulk CSV export is restricted to Ops Leads and Finance roles.', 'admin_meera', 'admin', 'agreed', ?)
                """,
                (now, now),
            )
        conn.commit()
    finally:
        conn.close()
