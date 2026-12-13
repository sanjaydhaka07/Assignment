# Decision Log — Approaches Considered, Rejected & Implemented

This document records architectural and product decisions made while building the Autonomous AI Product & Engineering Agent, including alternatives rejected and reasoning.

---

### DL-001: Custom Explicit Agent Loop vs. Heavy Orchestration Frameworks (LangChain / CrewAI)
- **Considered**: LangGraph, CrewAI, AutoGen, vs. a direct Python tool-calling loop over the official `google-genai` Interactions API.
- **Rejected**: Heavy multi-agent frameworks. They obscure prompt/tool-call boundaries, complicate live workflow debugging during evaluation, and hide state transitions behind framework abstractions.
- **Implemented**: Direct tool-calling loop in `backend/app/agent.py` (~180 lines) using `google-genai` (`client.interactions.create`) with explicit step persistence in SQLite.
- **Reasoning**: Full transparency for audit logs, trivial to modify workflows live, zero framework lock-in, and exact token/latency accounting per step.

### DL-002: Client-Persisted Step History (`store=False`) vs. Server-Side `previous_interaction_id`
- **Considered**: Relying solely on Gemini's server-side `previous_interaction_id` (`store=True`).
- **Rejected**: Free-tier retention expires after 1 day, and multi-stakeholder threads (e.g., Scenario 4 where Stakeholder B joins Stakeholder A's feature thread) require inspecting, auditing, and replaying state across server restarts.
- **Implemented**: Persist the full typed `steps` array (`user_input`, `thought`, `function_call`, `function_result`, `model_output`) in SQLite (`conversations.steps_json`) and pass `store=False`.
- **Reasoning**: Survives restarts, preserves Gemini thought signatures verbatim, and enables full state inspection and deterministic replay.

### DL-003: Staging Verified Diffs in PR Records vs. Direct Sandbox Mutation
- **Considered**: Allowing the AI agent to leave edits directly in `sandbox_app/app.py`.
- **Rejected**: Violates the safety requirement ("The AI must not make unauthorised production changes") and makes Scenario 5 (failed fix) pollute the working tree.
- **Implemented**: `propose_and_test_sandbox_patch` temporarily applies a patch, runs `pytest`, captures the unified diff and test output, and **always restores the original file** immediately. Only when tests pass is the patch staged as a `pending_review` Pull Request (`PR-*`); an Engineer/Admin must approve & merge via HITL (`POST /api/prs/{id}/approve`) before the file is updated in production.
- **Reasoning**: Guarantees atomic, test-verified, human-approved deployments with automatic rollback if post-merge checks fail.

### DL-004: Structured Claim Ledger + Explicit Conflict Flagging vs. Free-Text PRD Overwrites
- **Considered**: Letting the LLM rewrite the PRD JSON document freely on every stakeholder message.
- **Rejected**: Causes silent overwriting of previously agreed requirements (failing Scenario 4).
- **Implemented**: `prd_claims` table tracks individual requirements with `author`, `author_role`, `topic`, and `status` (`proposed | agreed | disputed | superseded`). `upsert_prd_document` blocks updates whenever `prd_conflicts` has an open conflict, forcing explicit HITL conflict resolution (`POST /api/prds/{id}/conflicts/{conflict_id}/resolve`).
- **Reasoning**: Preserves an immutable audit trail of who agreed to what and prevents silent regressions.

### DL-005: Real Sandbox Domain ("FinCollect Ops & Dialer") vs. Mocked Tool Stubs
- **Considered**: Hardcoding fake log strings and mock test outputs inside tool functions.
- **Rejected**: Fails under unseen evaluation scenarios or deliberate failure injection.
- **Implemented**: Built a self-contained `sandbox_app/` containing a real SQLite DB (`sandbox.db`), runtime config (`config.json`), structured logs (`logs/app.log`), business logic (`app.py`), and `pytest` suite (`tests/test_collections.py`).
- **Reasoning**: The agent executes real read-only SQL queries, real log grep, real file reads, and real `pytest` subprocess runs.

### DL-006: Dual-Mode Evaluation Framework (Deterministic Invariants + Live LLM Eval)
- **Considered**: Manual-only testing or LLM-only evals.
- **Implemented**: `backend/evals/run_evals.py` supports `deterministic` (zero-cost invariant tests for RBAC, SQL read-only guardrails, config protection, patch rollback, and conflict locks) and `llm` (end-to-end Gemini evaluation against `dataset.json` measuring classification accuracy, tool grounding, latency, and USD cost).
- **Reasoning**: Enables instant CI regression checks (`deterministic`) plus real behavioral quality scoring (`llm`).

### DL-007: `thinking_level="medium"` for Interactive Agent Latency Optimization
- **Observed**: With `gemini-4-hydrogen`'s default `thinking_level="high"`, a 3-round-trip tool-calling turn averaged ~19–35 s per LLM call (~75 s total turn time).
- **Implemented**: Configured `GEMINI_THINKING_LEVEL=medium` (overridable via `.env`) in `backend/app/agent.py` via `generation_config={"thinking_level": GEMINI_THINKING_LEVEL}`.
- **Reasoning**: Significantly reduces thought-token generation latency for interactive multi-turn chat and tool calling while preserving strong coding/reasoning quality.
