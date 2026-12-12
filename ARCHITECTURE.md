# Architecture & Design Documentation

## 1. System Overview
The platform pairs an **Autonomous AI Product & Engineering Control Plane** (`backend/` + `frontend/`) with a **Live Sandbox Target Application** (`sandbox_app/`, *FinCollect Ops & Dialer*) so the agent investigates real logs, SQLite records, configuration files, and `pytest` suites before taking action.

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    React Control Plane (frontend/)                      │
│  Chat Workspace │ Role Switcher (RBAC) │ Trace & Cost │ PRD/PR HITL UI  │
└────────────────────────────────────┬────────────────────────────────────┘
                                     │ REST / JSON
┌────────────────────────────────────▼────────────────────────────────────┐
│                     FastAPI Platform Backend (backend/)                 │
│                                                                         │
│  ┌─────────────────────┐   ┌────────────────────┐   ┌────────────────┐  │
│  │ Gemini Agent Loop   │   │ RBAC & Guardrails  │   │ Ownership &    │  │
│  │ (google-genai       │◄─►│ reporter/pm/eng/   │◄─►│ Follow-Up      │  │
│  │  Interactions API)  │   │ admin permissions  │   │ Engine         │  │
│  └─────────┬───────────┘   └────────────────────┘   └────────────────┘  │
│            │ Tool Calls (Audited: tokens, latency, USD cost)            │
│  ┌─────────▼─────────────────────────────────────────────────────────┐  │
│  │                       Sandboxed Tool Layer                        │  │
│  │  • KB & Duplicate Search (SQLite)  • Read-only SQLite Query       │  │
│  │  • Log & Source File Inspector     • Patch + Pytest + PR Staging  │  │
│  │  • Re-entrant Classifier           • Conflict-Safe PRD & Claims   │  │
│  └─────────┬────────────────────────────────────────┬────────────────┘  │
└────────────┼────────────────────────────────────────┼───────────────────┘
             │                                        │
┌────────────▼──────────────┐              ┌──────────▼──────────────────┐
│  Platform State DB        │              │  Sandbox Target App         │
│  (backend/data/platform.db)│              │  (sandbox_app/)             │
│  conversations, tickets,  │              │  app.py, config.json,       │
│  prds, prd_claims,        │              │  sandbox.db, logs/app.log,  │
│  prd_conflicts, prs,      │              │  tests/test_collections.py  │
│  follow_ups, kb, audit    │              └─────────────────────────────┘
└───────────────────────────┘
```

## 2. Core Workflows

### A. Dynamic Requirement Gathering & Re-Entrant Classification
- The agent maintains persistent conversation steps in `conversations.steps_json`.
- Before classifying or proposing action, it searches `knowledge_base` (business rules, product docs, historical bugs/PRDs, human feedback) and `find_similar_issues`.
- `update_classification` records classification changes in `classification_history`. If initial assumptions (e.g., "agents can't call after 7 PM" -> suspected `bug`) are disproven by `BR-001` in KB + `config.json`, the agent re-classifies to `config_operational` with an evidence-backed explanation.

### B. Autonomous Bug Resolution & Failure Recovery
1. Inspect logs (`read_sandbox_logs`), DB (`query_sandbox_db`), code (`read_sandbox_file`), and reproduce via `run_sandbox_tests`.
2. Call `propose_and_test_sandbox_patch` to apply a candidate diff temporarily and run `pytest`.
3. **If tests pass**: Original file is restored untouched; a `pull_requests` entry (`pending_review`) and follow-up for `engineer` are created. Merging requires Engineer/Admin HITL approval (`POST /api/prs/{id}/approve`).
4. **If tests fail**: Original file is restored immediately; full pytest failure output is returned to the agent to revise its hypothesis (up to `MAX_PATCH_RETRIES=2`), after which it escalates to an Engineer via `create_or_update_ticket(status="escalated")` with the investigation dossier.

### C. Product Requirement Management & Conflict Protection
- Requirements are decomposed into `prd_claims` (`proposed`, `agreed`, `disputed`, `superseded`).
- When a stakeholder introduces a requirement contradicting an existing claim, `flag_prd_conflict` creates a `prd_conflicts` record, sets PRD status to `conflict_pending_resolution`, and blocks `upsert_prd_document` / `approve` until a Stakeholder/Admin resolves the conflict via HITL.

### D. Ownership, Continuous Learning & Observability
- **Post-Resolution Validation**: Merged PRs transition tickets to `resolved_pending_validation`; the original requester validates closure (`closed`) or reopens (`reopened`).
- **Continuous Learning**: Merged PR diffs (`resolved_bug`), rejected PRs (`human_feedback`), approved PRDs (`historical_prd`), and explicit user corrections (`POST /api/feedback`) are indexed into `knowledge_base` for future retrieval.
- **Observability**: Every LLM turn and tool call logs model, input/output/thought tokens, latency (ms), and estimated USD cost in `audit_logs`.
