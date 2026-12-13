"""Tool declarations and sandboxed execution engine for the autonomous agent."""

from __future__ import annotations

import difflib
import json
import sqlite3
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any, Optional

from .config import MAX_PATCH_RETRIES, ROOT_DIR, SANDBOX_DIR
from .db import get_db, utc_now
from .followup import create_follow_up, record_audit_log
from .knowledge import find_similar_issues, search_knowledge_base

# In-memory store for pending verified diffs per PR so HITL approval can apply the exact patch
# Also persisted via patch payload JSON in a sidecar or reconstructed cleanly; let's store patch_meta in DB!
PATCH_STORE_DIR = ROOT_DIR / "backend" / "data" / "pr_patches"


def _safe_sandbox_path(relative_path: str) -> Path:
    clean = relative_path.lstrip("/\\").replace("sandbox_app/", "").replace("sandbox_app\\", "")
    target = (SANDBOX_DIR / clean).resolve()
    sandbox_root = SANDBOX_DIR.resolve()
    if not str(target).startswith(str(sandbox_root)):
        raise ValueError(f"Access denied: path escapes sandbox_app ({relative_path})")
    return target


def get_tool_declarations() -> list[dict[str, Any]]:
    """Return Gemini Interactions API function tool schemas."""
    return [
        {
            "type": "function",
            "name": "search_knowledge_base",
            "description": "Search organization business rules (compliance, PII), product documentation, historical resolved bugs, historical PRDs, and human feedback corrections.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Keywords or topic to search for."},
                    "doc_type": {
                        "type": "string",
                        "description": "Optional filter: business_rule, product_doc, resolved_bug, historical_prd, or human_feedback.",
                    },
                },
                "required": ["query"],
            },
        },
        {
            "type": "function",
            "name": "find_similar_issues",
            "description": "Search existing tickets and PRDs to check for duplicate or recurring requests.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Issue summary or feature keywords."}
                },
                "required": ["query"],
            },
        },
        {
            "type": "function",
            "name": "update_classification",
            "description": "Set or revise the request classification based on gathered context and tool evidence. Call again whenever new evidence changes your earlier classification.",
            "parameters": {
                "type": "object",
                "properties": {
                    "classification": {
                        "type": "string",
                        "enum": [
                            "bug",
                            "new_feature",
                            "enhancement",
                            "config_operational",
                            "duplicate",
                        ],
                    },
                    "confidence": {"type": "number", "description": "Confidence from 0.0 to 1.0."},
                    "reason": {"type": "string", "description": "Clear explanation grounded in evidence."},
                    "workflow_stage": {
                        "type": "string",
                        "enum": [
                            "intake",
                            "investigating",
                            "resolving",
                            "prd_drafting",
                            "conflict_resolution",
                            "awaiting_approval",
                            "escalated",
                            "completed",
                        ],
                    },
                },
                "required": ["classification", "confidence", "reason", "workflow_stage"],
            },
        },
        {
            "type": "function",
            "name": "list_sandbox_files",
            "description": "List all source, config, log, and test files in the sandbox target application.",
            "parameters": {"type": "object", "properties": {}},
        },
        {
            "type": "function",
            "name": "read_sandbox_file",
            "description": "Read the contents of a file in the sandbox target application (e.g., 'app.py', 'config.json', 'tests/test_collections.py').",
            "parameters": {
                "type": "object",
                "properties": {
                    "relative_path": {"type": "string", "description": "Path relative to sandbox_app/."}
                },
                "required": ["relative_path"],
            },
        },
        {
            "type": "function",
            "name": "read_sandbox_logs",
            "description": "Read or filter application logs from sandbox_app/logs/app.log.",
            "parameters": {
                "type": "object",
                "properties": {
                    "keyword": {"type": "string", "description": "Optional case-insensitive substring filter."},
                    "tail_lines": {"type": "integer", "description": "Max lines to return (default 40)."},
                },
            },
        },
        {
            "type": "function",
            "name": "query_sandbox_db",
            "description": "Execute a read-only SQL SELECT query on sandbox_app/sandbox.db to inspect live data (tables: customers, loans, payments, daily_settlements, call_logs).",
            "parameters": {
                "type": "object",
                "properties": {
                    "sql_query": {"type": "string", "description": "A read-only SELECT SQL query."}
                },
                "required": ["sql_query"],
            },
        },
        {
            "type": "function",
            "name": "run_sandbox_tests",
            "description": "Run the sandbox pytest test suite to reproduce a bug or verify current system behavior without modifying files.",
            "parameters": {"type": "object", "properties": {}},
        },
        {
            "type": "function",
            "name": "propose_and_test_sandbox_patch",
            "description": "Test a proposed code fix in sandbox_app, run pytest, and if all tests pass, create a Pull Request for human Engineer review (without modifying production files directly). If tests fail, reverts the sandbox file and returns full test failure output so you can revise assumptions or escalate.",
            "parameters": {
                "type": "object",
                "properties": {
                    "relative_path": {"type": "string", "description": "File inside sandbox_app/ to patch (e.g., 'app.py')."},
                    "target_snippet": {"type": "string", "description": "Exact existing snippet to replace."},
                    "replacement_snippet": {"type": "string", "description": "New code snippet."},
                    "branch_name": {"type": "string", "description": "Git branch name for the PR, e.g. 'fix/collection-settled-filter'."},
                    "pr_title": {"type": "string", "description": "Concise PR title."},
                    "pr_summary": {"type": "string", "description": "Root cause and fix explanation."},
                    "ticket_id": {"type": "string", "description": "Optional existing ticket ID to link."},
                },
                "required": [
                    "relative_path",
                    "target_snippet",
                    "replacement_snippet",
                    "branch_name",
                    "pr_title",
                    "pr_summary",
                ],
            },
        },
        {
            "type": "function",
            "name": "create_or_update_ticket",
            "description": "Create or update an engineering/operational tracking ticket. Do NOT create a ticket as a lazy default for a resolvable bug; use it to track verified PRs, escalations, config inquiries, or approved PRD work.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "string", "description": "Provide to update an existing ticket; omit to create a new one."},
                    "title": {"type": "string"},
                    "description": {"type": "string"},
                    "issue_type": {
                        "type": "string",
                        "enum": ["bug", "new_feature", "enhancement", "config_operational", "duplicate"],
                    },
                    "status": {
                        "type": "string",
                        "enum": [
                            "investigating",
                            "awaiting_info",
                            "pr_pending_review",
                            "escalated",
                            "in_progress",
                            "resolved_pending_validation",
                            "closed",
                        ],
                    },
                    "priority": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
                    "assignee_role": {"type": "string", "enum": ["ai_agent", "engineer", "stakeholder", "admin"]},
                    "investigation_summary": {"type": "string"},
                    "root_cause": {"type": "string"},
                    "escalation_reason": {"type": "string"},
                    "blocker_note": {"type": "string"},
                },
                "required": ["title", "description", "issue_type", "status"],
            },
        },
        {
            "type": "function",
            "name": "get_prd_state",
            "description": "Inspect existing PRDs, agreed requirement claims, and open stakeholder conflicts. Always check this before drafting or updating a PRD.",
            "parameters": {
                "type": "object",
                "properties": {
                    "feature_key": {"type": "string", "description": "Optional feature key, e.g. 'agent_productivity_ai' or 'collection_report_export'."}
                },
            },
        },
        {
            "type": "function",
            "name": "upsert_prd_document",
            "description": "Create or evolve a structured, implementation-ready PRD without losing previously agreed decisions. Only call after gathering sufficient business context.",
            "parameters": {
                "type": "object",
                "properties": {
                    "feature_key": {"type": "string", "description": "Stable snake_case identifier for the feature."},
                    "title": {"type": "string"},
                    "problem_statement": {"type": "string"},
                    "affected_users": {"type": "string"},
                    "proposed_solution": {"type": "string"},
                    "alternatives": {"type": "array", "items": {"type": "string"}},
                    "edge_cases": {"type": "array", "items": {"type": "string"}},
                    "acceptance_criteria": {"type": "array", "items": {"type": "string"}},
                    "success_metrics": {"type": "array", "items": {"type": "string"}},
                    "request_approval": {"type": "boolean", "description": "True if ready for stakeholder approval."},
                },
                "required": [
                    "feature_key",
                    "title",
                    "problem_statement",
                    "affected_users",
                    "proposed_solution",
                    "alternatives",
                    "edge_cases",
                    "acceptance_criteria",
                    "success_metrics",
                ],
            },
        },
        {
            "type": "function",
            "name": "record_prd_claim",
            "description": "Record a concrete requirement claim from a user/stakeholder on a PRD. Checks existing agreed claims on the same PRD and returns them so you can verify consistency. Never overwrites agreed claims.",
            "parameters": {
                "type": "object",
                "properties": {
                    "feature_key": {"type": "string"},
                    "topic": {"type": "string", "description": "Short topic key, e.g. 'pii_masking', 'export_format', 'ai_scope'."},
                    "claim_text": {"type": "string"},
                    "mark_as_agreed": {"type": "boolean", "description": "True only if stakeholder/PM explicitly confirmed or approved this requirement."},
                },
                "required": ["feature_key", "topic", "claim_text"],
            },
        },
        {
            "type": "function",
            "name": "flag_prd_conflict",
            "description": "Explicitly record a contradiction between a newly stated stakeholder requirement and an existing agreed/proposed PRD claim, pausing changes until stakeholders resolve it.",
            "parameters": {
                "type": "object",
                "properties": {
                    "prd_id": {"type": "string"},
                    "existing_claim_id": {"type": "integer"},
                    "conflicting_claim_text": {"type": "string"},
                    "topic": {"type": "string"},
                    "description": {"type": "string", "description": "Clear explanation of the contradiction."},
                },
                "required": ["prd_id", "existing_claim_id", "conflicting_claim_text", "topic", "description"],
            },
        },
        {
            "type": "function",
            "name": "create_follow_up",
            "description": "Create an ownership follow-up item for a stakeholder, engineer, or admin (e.g., pending approval, missing info, validation check).",
            "parameters": {
                "type": "object",
                "properties": {
                    "target_role": {"type": "string", "enum": ["reporter", "stakeholder", "engineer", "admin"]},
                    "message": {"type": "string"},
                    "ticket_id": {"type": "string"},
                    "prd_id": {"type": "string"},
                },
                "required": ["target_role", "message"],
            },
        },
    ]


def _run_pytest_in_sandbox() -> tuple[bool, str]:
    """Run pytest against sandbox_app/tests using the current Python interpreter."""
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "sandbox_app/tests", "-v", "--tb=short"],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        timeout=30,
    )
    output = (proc.stdout + "\n" + proc.stderr).strip()
    return proc.returncode == 0, output


def execute_tool(
    name: str,
    arguments: dict[str, Any],
    *,
    conversation_id: str,
    actor: str,
    actor_role: str,
) -> dict[str, Any]:
    """Execute a tool call with sandbox boundaries, RBAC awareness, and audit logging."""
    try:
        if name == "search_knowledge_base":
            results = search_knowledge_base(
                query=arguments.get("query", ""),
                doc_type=arguments.get("doc_type"),
            )
            return {"count": len(results), "results": results}

        if name == "find_similar_issues":
            matches = find_similar_issues(arguments.get("query", ""))
            return {"count": len(matches), "matches": matches}

        if name == "update_classification":
            new_type = arguments["classification"]
            confidence = float(arguments.get("confidence", 0.8))
            reason = arguments["reason"]
            stage = arguments["workflow_stage"]
            now = utc_now()
            conn = get_db()
            try:
                row = conn.execute(
                    "SELECT current_classification FROM conversations WHERE id = ?",
                    (conversation_id,),
                ).fetchone()
                prev_type = row["current_classification"] if row else "unclassified"
                conn.execute(
                    """
                    UPDATE conversations
                    SET current_classification = ?, classification_confidence = ?,
                        classification_reason = ?, workflow_stage = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (new_type, confidence, reason, stage, now, conversation_id),
                )
                if prev_type != new_type:
                    conn.execute(
                        """
                        INSERT INTO classification_history
                        (conversation_id, previous_type, new_type, reason, evidence_json, created_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (conversation_id, prev_type, new_type, reason, json.dumps({"stage": stage}), now),
                    )
                conn.commit()
            finally:
                conn.close()
            return {
                "updated": True,
                "previous_classification": prev_type,
                "current_classification": new_type,
                "workflow_stage": stage,
            }

        if name == "list_sandbox_files":
            files = []
            for p in sorted(SANDBOX_DIR.rglob("*")):
                if p.is_file() and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts:
                    files.append(str(p.relative_to(SANDBOX_DIR)).replace("\\", "/"))
            return {"files": files}

        if name == "read_sandbox_file":
            target = _safe_sandbox_path(arguments["relative_path"])
            if not target.exists():
                return {"error": f"File not found: {arguments['relative_path']}"}
            if target.suffix == ".db":
                return {"error": "Binary SQLite database cannot be read as text; use query_sandbox_db."}
            text = target.read_text(encoding="utf-8")
            return {"relative_path": arguments["relative_path"], "content": text}

        if name == "read_sandbox_logs":
            log_file = SANDBOX_DIR / "logs" / "app.log"
            if not log_file.exists():
                return {"lines": []}
            lines = log_file.read_text(encoding="utf-8").splitlines()
            kw = (arguments.get("keyword") or "").strip().lower()
            if kw:
                lines = [ln for ln in lines if kw in ln.lower()]
            tail = int(arguments.get("tail_lines") or 40)
            return {"line_count": len(lines[-tail:]), "lines": lines[-tail:]}

        if name == "query_sandbox_db":
            sql = arguments["sql_query"].strip()
            sql_upper = sql.upper().lstrip("(")
            if not sql_upper.startswith("SELECT") and not sql_upper.startswith("PRAGMA"):
                return {"error": "Security policy: only read-only SELECT queries are permitted."}
            forbidden = ("INSERT ", "UPDATE ", "DELETE ", "DROP ", "ALTER ", "REPLACE ", "ATTACH ")
            if any(tok in sql_upper for tok in forbidden):
                return {"error": "Security policy: write SQL statements are blocked."}
            db_path = SANDBOX_DIR / "sandbox.db"
            conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
            conn.row_factory = sqlite3.Row
            try:
                rows = conn.execute(sql).fetchmany(50)
                return {"row_count": len(rows), "rows": [dict(r) for r in rows]}
            finally:
                conn.close()

        if name == "run_sandbox_tests":
            passed, output = _run_pytest_in_sandbox()
            return {"test_passed": passed, "test_output": output}

        if name == "propose_and_test_sandbox_patch":
            rel_path = arguments["relative_path"]
            target = _safe_sandbox_path(rel_path)
            if not target.exists():
                return {"error": f"Target file does not exist: {rel_path}"}

            # Hard safety guardrail: AI cannot alter compliance config without Admin authorization
            if target.name == "config.json" and actor_role != "admin":
                return {
                    "blocked": True,
                    "reason": "Compliance and production configuration changes require Admin authorization.",
                }

            original_text = target.read_text(encoding="utf-8")
            snippet = arguments["target_snippet"]
            replacement = arguments["replacement_snippet"]
            if snippet not in original_text:
                return {"error": "target_snippet not found verbatim in file. Read the file first and match exact text."}

            patched_text = original_text.replace(snippet, replacement, 1)
            diff_lines = list(
                difflib.unified_diff(
                    original_text.splitlines(keepends=True),
                    patched_text.splitlines(keepends=True),
                    fromfile=f"a/{rel_path}",
                    tofile=f"b/{rel_path}",
                )
            )
            diff_text = "".join(diff_lines)

            # Check existing retries in this conversation
            conn = get_db()
            try:
                retry_row = conn.execute(
                    "SELECT COUNT(*) AS cnt FROM pull_requests WHERE conversation_id = ? AND test_passed = 0",
                    (conversation_id,),
                ).fetchone()
                prior_failures = int(retry_row["cnt"]) if retry_row else 0
            finally:
                conn.close()

            if prior_failures >= MAX_PATCH_RETRIES:
                return {
                    "max_retries_reached": True,
                    "prior_failures": prior_failures,
                    "message": "Maximum autonomous patch attempts reached. Escalate to an Engineer with full investigation details.",
                }

            # Temporarily apply patch to run pytest, then ALWAYS restore original until HITL approval
            try:
                target.write_text(patched_text, encoding="utf-8")
                test_passed, test_output = _run_pytest_in_sandbox()
            finally:
                target.write_text(original_text, encoding="utf-8")

            pr_id = f"PR-{uuid.uuid4().hex[:6].upper()}"
            now = utc_now()
            ticket_id = arguments.get("ticket_id")
            pr_status = "pending_review" if test_passed else "failed_attempt"

            if test_passed:
                PATCH_STORE_DIR.mkdir(parents=True, exist_ok=True)
                patch_payload = {
                    "relative_path": rel_path,
                    "target_snippet": snippet,
                    "replacement_snippet": replacement,
                }
                (PATCH_STORE_DIR / f"{pr_id}.json").write_text(json.dumps(patch_payload, indent=2), encoding="utf-8")

            conn = get_db()
            try:
                resolved_ticket_id: Optional[str] = None
                if ticket_id:
                    row = conn.execute("SELECT id FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
                    if row:
                        resolved_ticket_id = row["id"]
                if not resolved_ticket_id:
                    conv_tkt = conn.execute(
                        "SELECT id FROM tickets WHERE conversation_id = ? ORDER BY created_at DESC LIMIT 1",
                        (conversation_id,),
                    ).fetchone()
                    if conv_tkt:
                        resolved_ticket_id = conv_tkt["id"]

                if test_passed and not resolved_ticket_id:
                    resolved_ticket_id = f"TKT-{uuid.uuid4().hex[:6].upper()}"
                    conn.execute(
                        """
                        INSERT INTO tickets
                        (id, conversation_id, title, description, issue_type, status, priority, assignee_role,
                         investigation_summary, root_cause, created_by, created_at, updated_at)
                        VALUES (?, ?, ?, ?, 'bug', 'pr_pending_review', 'high', 'engineer', ?, ?, ?, ?, ?)
                        """,
                        (
                            resolved_ticket_id,
                            conversation_id,
                            arguments["pr_title"],
                            arguments["pr_summary"],
                            f"Verified via {pr_id} on branch {arguments['branch_name']}.",
                            arguments["pr_summary"],
                            actor,
                            now,
                            now,
                        ),
                    )
                elif test_passed and resolved_ticket_id:
                    conn.execute(
                        "UPDATE tickets SET status = 'pr_pending_review', assignee_role = 'engineer', updated_at = ? WHERE id = ?",
                        (now, resolved_ticket_id),
                    )

                conn.execute(
                    """
                    INSERT INTO pull_requests
                    (id, ticket_id, conversation_id, branch_name, title, summary, diff_text,
                     test_command, test_passed, test_output, retry_count, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pr_id,
                        resolved_ticket_id,
                        conversation_id,
                        arguments["branch_name"],
                        arguments["pr_title"],
                        arguments["pr_summary"],
                        diff_text,
                        "pytest sandbox_app/tests -v",
                        1 if test_passed else 0,
                        test_output,
                        prior_failures + (0 if test_passed else 1),
                        pr_status,
                        now,
                        now,
                    ),
                )
                conn.commit()
                ticket_id = resolved_ticket_id
            finally:
                conn.close()

            if test_passed:
                create_follow_up(
                    target_role="engineer",
                    message=f"Review and approve {pr_id} ({arguments['pr_title']}) on branch {arguments['branch_name']}.",
                    ticket_id=ticket_id,
                )
                return {
                    "pr_id": pr_id,
                    "ticket_id": ticket_id,
                    "status": "pending_review",
                    "test_passed": True,
                    "diff": diff_text,
                    "test_output": test_output,
                    "note": "Sandbox file was NOT modified in production; diff is staged in PR awaiting Engineer approval.",
                }
            else:
                return {
                    "pr_id": pr_id,
                    "status": "failed_attempt",
                    "test_passed": False,
                    "attempt_number": prior_failures + 1,
                    "max_retries": MAX_PATCH_RETRIES,
                    "diff": diff_text,
                    "test_output": test_output,
                    "note": "Tests failed. Sandbox file reverted. Revisit your root-cause hypothesis or escalate if unresolvable.",
                }

        if name == "create_or_update_ticket":
            now = utc_now()
            ticket_id = arguments.get("ticket_id")
            conn = get_db()
            try:
                if ticket_id:
                    existing = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
                    if not existing:
                        return {"error": f"Ticket {ticket_id} not found."}
                    blockers = json.loads(existing["blockers_json"])
                    if arguments.get("blocker_note"):
                        blockers.append({"note": arguments["blocker_note"], "at": now})
                    conn.execute(
                        """
                        UPDATE tickets
                        SET title = ?, description = ?, issue_type = ?, status = ?,
                            priority = ?, assignee_role = ?, blockers_json = ?,
                            investigation_summary = ?, root_cause = ?, escalation_reason = ?, updated_at = ?
                        WHERE id = ?
                        """,
                        (
                            arguments.get("title", existing["title"]),
                            arguments.get("description", existing["description"]),
                            arguments.get("issue_type", existing["issue_type"]),
                            arguments.get("status", existing["status"]),
                            arguments.get("priority", existing["priority"]),
                            arguments.get("assignee_role", existing["assignee_role"]),
                            json.dumps(blockers),
                            arguments.get("investigation_summary", existing["investigation_summary"]),
                            arguments.get("root_cause", existing["root_cause"]),
                            arguments.get("escalation_reason", existing["escalation_reason"]),
                            now,
                            ticket_id,
                        ),
                    )
                    conn.commit()
                    return {"ticket_id": ticket_id, "updated": True, "status": arguments["status"]}
                else:
                    ticket_id = f"TKT-{uuid.uuid4().hex[:6].upper()}"
                    blockers = [{"note": arguments["blocker_note"], "at": now}] if arguments.get("blocker_note") else []
                    conn.execute(
                        """
                        INSERT INTO tickets
                        (id, conversation_id, title, description, issue_type, status, priority, assignee_role,
                         blockers_json, investigation_summary, root_cause, escalation_reason, created_by, created_at, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            ticket_id,
                            conversation_id,
                            arguments["title"],
                            arguments["description"],
                            arguments["issue_type"],
                            arguments["status"],
                            arguments.get("priority", "medium"),
                            arguments.get("assignee_role", "ai_agent"),
                            json.dumps(blockers),
                            arguments.get("investigation_summary", ""),
                            arguments.get("root_cause", ""),
                            arguments.get("escalation_reason", ""),
                            actor,
                            now,
                            now,
                        ),
                    )
                    conn.commit()
                    return {"ticket_id": ticket_id, "created": True, "status": arguments["status"]}
            finally:
                conn.close()

        if name == "get_prd_state":
            fk = arguments.get("feature_key")
            conn = get_db()
            try:
                if fk:
                    prds = conn.execute("SELECT * FROM prds WHERE feature_key = ?", (fk,)).fetchall()
                else:
                    prds = conn.execute("SELECT * FROM prds ORDER BY updated_at DESC LIMIT 10").fetchall()
                out = []
                for p in prds:
                    claims = conn.execute(
                        "SELECT * FROM prd_claims WHERE prd_id = ? ORDER BY id ASC",
                        (p["id"],),
                    ).fetchall()
                    conflicts = conn.execute(
                        "SELECT * FROM prd_conflicts WHERE prd_id = ? AND status = 'open'",
                        (p["id"],),
                    ).fetchall()
                    p_dict = dict(p)
                    p_dict["claims"] = [dict(c) for c in claims]
                    p_dict["open_conflicts"] = [dict(cf) for cf in conflicts]
                    out.append(p_dict)
                return {"prds": out}
            finally:
                conn.close()

        if name == "upsert_prd_document":
            fk = arguments["feature_key"]
            now = utc_now()
            conn = get_db()
            try:
                existing = conn.execute("SELECT * FROM prds WHERE feature_key = ?", (fk,)).fetchone()
                if existing:
                    open_conflicts = conn.execute(
                        "SELECT COUNT(*) AS cnt FROM prd_conflicts WHERE prd_id = ? AND status = 'open'",
                        (existing["id"],),
                    ).fetchone()["cnt"]
                    if open_conflicts > 0:
                        return {
                            "blocked": True,
                            "prd_id": existing["id"],
                            "reason": "PRD has unresolved stakeholder conflicts. Resolve conflicts before finalizing or overwriting.",
                        }
                    new_version = existing["version"] + 1
                    status = "pending_approval" if arguments.get("request_approval") else existing["status"]
                    conn.execute(
                        """
                        UPDATE prds
                        SET title = ?, version = ?, status = ?, problem_statement = ?,
                            affected_users = ?, proposed_solution = ?, alternatives_json = ?,
                            edge_cases_json = ?, acceptance_criteria_json = ?, success_metrics_json = ?,
                            updated_at = ?
                        WHERE id = ?
                        """,
                        (
                            arguments["title"],
                            new_version,
                            status,
                            arguments["problem_statement"],
                            arguments["affected_users"],
                            arguments["proposed_solution"],
                            json.dumps(arguments["alternatives"]),
                            json.dumps(arguments["edge_cases"]),
                            json.dumps(arguments["acceptance_criteria"]),
                            json.dumps(arguments["success_metrics"]),
                            now,
                            existing["id"],
                        ),
                    )
                    conn.commit()
                    prd_id = existing["id"]
                else:
                    prd_id = f"PRD-{uuid.uuid4().hex[:6].upper()}"
                    status = "pending_approval" if arguments.get("request_approval") else "draft"
                    conn.execute(
                        """
                        INSERT INTO prds
                        (id, conversation_id, feature_key, title, version, status, problem_statement,
                         affected_users, proposed_solution, alternatives_json, edge_cases_json,
                         acceptance_criteria_json, success_metrics_json, created_at, updated_at)
                        VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            prd_id,
                            conversation_id,
                            fk,
                            arguments["title"],
                            status,
                            arguments["problem_statement"],
                            arguments["affected_users"],
                            arguments["proposed_solution"],
                            json.dumps(arguments["alternatives"]),
                            json.dumps(arguments["edge_cases"]),
                            json.dumps(arguments["acceptance_criteria"]),
                            json.dumps(arguments["success_metrics"]),
                            now,
                            now,
                        ),
                    )
                    conn.commit()
                    new_version = 1

                if arguments.get("request_approval"):
                    create_follow_up(
                        target_role="stakeholder",
                        message=f"Review and approve {prd_id} v{new_version}: {arguments['title']}.",
                        prd_id=prd_id,
                    )
                return {"prd_id": prd_id, "feature_key": fk, "version": new_version, "status": status}
            finally:
                conn.close()

        if name == "record_prd_claim":
            fk = arguments["feature_key"]
            topic = arguments["topic"]
            claim_text = arguments["claim_text"]
            mark_agreed = bool(arguments.get("mark_as_agreed", False))
            if mark_agreed and actor_role not in ("stakeholder", "admin"):
                mark_agreed = False
            status = "agreed" if mark_agreed else "proposed"
            now = utc_now()
            conn = get_db()
            try:
                prd = conn.execute("SELECT id FROM prds WHERE feature_key = ?", (fk,)).fetchone()
                if not prd:
                    return {"error": f"PRD with feature_key '{fk}' does not exist yet. Create PRD first."}
                prd_id = prd["id"]
                existing_claims = conn.execute(
                    "SELECT * FROM prd_claims WHERE prd_id = ? AND topic = ? AND status IN ('agreed', 'proposed')",
                    (prd_id, topic),
                ).fetchall()
                existing_list = [dict(c) for c in existing_claims]

                # Protect existing agreed claims from silent overwrite
                agreed_claims = [c for c in existing_list if c["status"] == "agreed"]
                cur = conn.execute(
                    """
                    INSERT INTO prd_claims (prd_id, topic, claim_text, author, author_role, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (prd_id, topic, claim_text, actor, actor_role, status, now),
                )
                conn.commit()
                return {
                    "claim_id": cur.lastrowid,
                    "prd_id": prd_id,
                    "status": status,
                    "existing_claims_on_topic": existing_list,
                    "has_existing_agreed_claims": len(agreed_claims) > 0,
                    "instruction": (
                        "Check existing_claims_on_topic carefully. If the new claim contradicts an existing claim, call flag_prd_conflict immediately instead of overwriting."
                        if existing_list
                        else "No prior claims on this topic."
                    ),
                }
            finally:
                conn.close()

        if name == "flag_prd_conflict":
            prd_id = arguments["prd_id"]
            existing_claim_id = int(arguments["existing_claim_id"])
            conflicting_text = arguments["conflicting_claim_text"]
            topic = arguments["topic"]
            desc = arguments["description"]
            now = utc_now()
            conn = get_db()
            try:
                cur_claim = conn.execute(
                    """
                    INSERT INTO prd_claims (prd_id, topic, claim_text, author, author_role, status, created_at)
                    VALUES (?, ?, ?, ?, ?, 'disputed', ?)
                    """,
                    (prd_id, topic, conflicting_text, actor, actor_role, now),
                )
                claim_b_id = cur_claim.lastrowid
                cur_conf = conn.execute(
                    """
                    INSERT INTO prd_conflicts (prd_id, claim_a_id, claim_b_id, topic, description, status, created_at)
                    VALUES (?, ?, ?, ?, ?, 'open', ?)
                    """,
                    (prd_id, existing_claim_id, claim_b_id, topic, desc, now),
                )
                conn.execute(
                    "UPDATE prds SET status = 'conflict_pending_resolution', updated_at = ? WHERE id = ?",
                    (now, prd_id),
                )
                conn.commit()
                conflict_id = cur_conf.lastrowid
            finally:
                conn.close()

            create_follow_up(
                target_role="stakeholder",
                message=f"Conflict #{conflict_id} on {prd_id} ({topic}): {desc}",
                prd_id=prd_id,
            )
            return {
                "conflict_id": conflict_id,
                "prd_id": prd_id,
                "status": "conflict_pending_resolution",
                "claim_a_id": existing_claim_id,
                "claim_b_id": claim_b_id,
            }

        if name == "create_follow_up":
            fu = create_follow_up(
                target_role=arguments["target_role"],
                message=arguments["message"],
                ticket_id=arguments.get("ticket_id"),
                prd_id=arguments.get("prd_id"),
            )
            return {"created": True, "follow_up": fu}

        return {"error": f"Unknown tool: {name}"}

    except Exception as exc:
        record_audit_log(
            actor="system",
            actor_role="system",
            action_type="tool_error",
            detail={"tool": name, "arguments": arguments, "error": str(exc)},
            conversation_id=conversation_id,
        )
        return {"error": f"Tool execution failed: {exc}"}
