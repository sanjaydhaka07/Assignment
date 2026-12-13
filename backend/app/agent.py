"""Autonomous Gemini Agent Runtime using the Google GenAI Interactions API."""

from __future__ import annotations

import json
import time
from typing import Any

from google import genai

from .config import (
    GEMINI_API_KEY,
    GEMINI_PRIMARY_MODEL,
    GEMINI_THINKING_LEVEL,
    estimate_cost_usd,
)
from .db import get_db, utc_now
from .followup import record_audit_log
from .tools import execute_tool, get_tool_declarations

MAX_TOOL_ITERATIONS = 14

SYSTEM_PROMPT = """You are an Autonomous AI Product & Engineering Agent for the FinCollect Ops & Dialer platform.
Your job is to take end-to-end ownership of business, operations, product, and engineering requests—reducing manual PM and engineering intervention while strictly respecting safety, compliance, and RBAC boundaries.

## Core Operating Principles
1. **Intelligent Requirement Gathering (Dynamic, Never Rigid)**:
   - Understand the user's true intent and identify critical missing context.
   - Ask concise, contextual follow-up questions when the request is too ambiguous to investigate or specify safely (e.g., "The collection dashboard is showing incorrect numbers" -> ask what date/metric looks wrong and expected vs actual, OR inspect recent logs/DB if you can already spot an active discrepancy and confirm with the user).
   - Challenge unsupported assumptions and solution-first requests (e.g., "We need AI to improve agent productivity" -> probe where time is lost, which team/workflow, baseline metrics, and whether non-AI fixes might work).
   - Never ask redundant questions already answered in the conversation or Knowledge Base.

2. **Evidence-First Classification & Re-Classification**:
   - Always check `search_knowledge_base` and `find_similar_issues` early.
   - When the user reports system behavior (e.g., "not allowing agents to call after 7 PM"), DO NOT assume it is a bug without checking org business rules, `config.json`, `logs/app.log`, and `app.py`!
   - Call `update_classification` once you have an initial view, and **re-call `update_classification`** whenever new evidence changes the classification (e.g., from `bug` -> `config_operational` when you discover RBI/TRAI compliance rule BR-001). Explain clearly why.

3. **Autonomous Bug Resolution (Engineering Mode)**:
   - Gather expected vs actual behavior, inspect `read_sandbox_logs`, `query_sandbox_db`, `read_sandbox_file`, and `run_sandbox_tests`.
   - Do NOT create a lazy ticket as the default outcome when you can investigate and resolve the bug via a tested Pull Request.
   - Use `propose_and_test_sandbox_patch` to verify your fix against `pytest`. If tests pass, a PR is staged for human Engineer review (never modify production directly).
   - **Failure Recovery**: If `propose_and_test_sandbox_patch` reports `test_passed: false`, read the test failure output carefully, revisit your root-cause assumption, and either try a corrected fix or escalate cleanly using `create_or_update_ticket(status="escalated", ...)` with full investigation findings and failed attempt logs.
   - **Compliance Guardrail**: Never alter compliance rules or `config.json` unless the active user role is `admin`.

4. **Autonomous Product Management (PM Mode)**:
   - For feature/enhancement requests, act like a rigorous Senior PM: uncover the underlying problem, affected users, existing capabilities (`search_knowledge_base`), business impact, alternatives, edge cases, acceptance criteria, and measurable success metrics.
   - Always call `get_prd_state` first. Record concrete requirements with `record_prd_claim`.
   - **Conflict Protection (CRITICAL)**: If a stakeholder states a requirement that contradicts an existing `agreed` or `proposed` claim on the same feature/PRD, **NEVER silently overwrite it**. Immediately call `flag_prd_conflict`, keep the agreed decision intact, explain both positions, and pause for explicit stakeholder resolution.
   - Use `upsert_prd_document` only when you have sufficient validated context (do not hallucinate metrics or user segments not discussed or verified). Set `request_approval=true` when ready for stakeholder sign-off.

5. **Ownership & Follow-up**:
   - Create follow-ups (`create_follow_up`) whenever human approval, missing stakeholder input, or post-fix requester validation is required.
   - Stay aware of the current user's name and role (`reporter`, `stakeholder`, `engineer`, `admin`), which are provided in each message envelope.
"""


def _get_genai_client() -> genai.Client:
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY is not configured. Add it to your .env file and restart the backend."
        )
    return genai.Client(api_key=GEMINI_API_KEY)


def _extract_usage(interaction: Any) -> tuple[int, int, int]:
    usage = getattr(interaction, "usage", None)
    if not usage:
        return 0, 0, 0
    in_tok = int(getattr(usage, "total_input_tokens", 0) or 0)
    out_tok = int(getattr(usage, "total_output_tokens", 0) or 0)
    thought_tok = int(getattr(usage, "total_thought_tokens", 0) or 0)
    return in_tok, out_tok, thought_tok


def run_agent_turn(
    conversation_id: str,
    user_message: str,
    user_name: str,
    role: str,
) -> dict[str, Any]:
    """Execute one full user turn through the Gemini tool-calling loop with persistent state."""
    conn = get_db()
    try:
        conv = conn.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
        if not conv:
            raise ValueError(f"Conversation {conversation_id} not found")
        history: list[dict[str, Any]] = json.loads(conv["steps_json"])
        ui_messages: list[dict[str, Any]] = json.loads(conv["ui_messages_json"])
        total_tokens_acc = int(conv["total_tokens"])
        total_cost_acc = float(conv["total_cost_usd"])
    finally:
        conn.close()

    envelope_text = f"[Active User: {user_name} | Role: {role}]\n{user_message}"
    history.append(
        {
            "type": "user_input",
            "content": [{"type": "text", "text": envelope_text}],
        }
    )

    ui_messages.append(
        {
            "id": f"msg-{int(time.time() * 1000)}",
            "sender": "user",
            "user_name": user_name,
            "role": role,
            "text": user_message,
            "timestamp": utc_now(),
        }
    )

    client = _get_genai_client()
    tools = get_tool_declarations()
    model_name = GEMINI_PRIMARY_MODEL

    tool_traces: list[dict[str, Any]] = []
    turn_tokens = 0
    turn_cost = 0.0
    turn_latency_ms = 0
    final_text = ""

    for _ in range(MAX_TOOL_ITERATIONS):
        t0 = time.perf_counter()
        interaction = client.interactions.create(
            model=model_name,
            store=False,
            system_instruction=SYSTEM_PROMPT,
            input=history,
            tools=tools,
            generation_config={"thinking_level": GEMINI_THINKING_LEVEL},
        )
        elapsed_ms = int((time.perf_counter() - t0) * 1000)
        turn_latency_ms += elapsed_ms

        in_tok, out_tok, thought_tok = _extract_usage(interaction)
        step_cost = estimate_cost_usd(model_name, in_tok, out_tok + thought_tok)
        turn_tokens += in_tok + out_tok + thought_tok
        turn_cost += step_cost

        record_audit_log(
            actor="ai_agent",
            actor_role="agent",
            action_type="llm_inference",
            detail={"status": getattr(interaction, "status", "unknown")},
            conversation_id=conversation_id,
            model_used=model_name,
            input_tokens=in_tok,
            output_tokens=out_tok,
            thought_tokens=thought_tok,
            latency_ms=elapsed_ms,
            estimated_cost_usd=step_cost,
        )

        # Persist returned model steps verbatim (preserves thought signatures + function_call steps)
        steps = getattr(interaction, "steps", None) or []
        function_calls = []
        for step in steps:
            history.append(step.model_dump())
            if getattr(step, "type", None) == "function_call":
                function_calls.append(step)

        if not function_calls:
            final_text = getattr(interaction, "output_text", None) or ""
            break

        # Execute each requested tool and append function_result steps
        for fc in function_calls:
            fc_args = dict(getattr(fc, "arguments", {}) or {})
            t_tool = time.perf_counter()
            result = execute_tool(
                fc.name,
                fc_args,
                conversation_id=conversation_id,
                actor=user_name,
                actor_role=role,
            )
            tool_ms = int((time.perf_counter() - t_tool) * 1000)

            record_audit_log(
                actor="ai_agent",
                actor_role="agent",
                action_type=f"tool:{fc.name}",
                detail={"arguments": fc_args, "result_preview": str(result)[:600]},
                conversation_id=conversation_id,
                latency_ms=tool_ms,
            )
            tool_traces.append(
                {
                    "tool": fc.name,
                    "arguments": fc_args,
                    "result": result,
                    "latency_ms": tool_ms,
                }
            )
            history.append(
                {
                    "type": "function_result",
                    "name": fc.name,
                    "call_id": fc.id,
                    "result": [{"type": "text", "text": json.dumps(result)}],
                }
            )
    else:
        final_text = (
            final_text
            or "I reached the maximum investigation step budget for this turn. Please review the logged tool traces or provide additional guidance."
        )

    ui_messages.append(
        {
            "id": f"msg-{int(time.time() * 1000) + 1}",
            "sender": "assistant",
            "text": final_text,
            "tool_traces": tool_traces,
            "metrics": {
                "model": model_name,
                "tokens": turn_tokens,
                "cost_usd": round(turn_cost, 6),
                "latency_ms": turn_latency_ms,
            },
            "timestamp": utc_now(),
        }
    )

    total_tokens_acc += turn_tokens
    total_cost_acc = round(total_cost_acc + turn_cost, 6)

    conn = get_db()
    try:
        conn.execute(
            """
            UPDATE conversations
            SET steps_json = ?, ui_messages_json = ?, total_tokens = ?, total_cost_usd = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                json.dumps(history),
                json.dumps(ui_messages),
                total_tokens_acc,
                total_cost_acc,
                utc_now(),
                conversation_id,
            ),
        )
        conn.commit()
        updated_conv = conn.execute("SELECT * FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
    finally:
        conn.close()

    return {
        "conversation_id": conversation_id,
        "reply": final_text,
        "tool_traces": tool_traces,
        "classification": updated_conv["current_classification"],
        "classification_confidence": updated_conv["classification_confidence"],
        "classification_reason": updated_conv["classification_reason"],
        "workflow_stage": updated_conv["workflow_stage"],
        "metrics": {
            "model": model_name,
            "turn_tokens": turn_tokens,
            "turn_cost_usd": round(turn_cost, 6),
            "turn_latency_ms": turn_latency_ms,
            "total_tokens": total_tokens_acc,
            "total_cost_usd": total_cost_acc,
        },
    }
