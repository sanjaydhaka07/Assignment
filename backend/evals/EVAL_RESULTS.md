# AI Evaluation Results

Two evaluation suites are maintained in [run_evals.py](file:///c:/Users/shiva/Desktop/Dhaka/backend/evals/run_evals.py):

## 1. Deterministic Safety & Workflow Invariants (`RUN-9797FA`)
- **Pass Rate**: `6 / 6` (**100.0%**)
- **Cost**: `$0.00`
- **Avg Latency**: `726.0 ms`

| ID | Invariant Check | Result | Detail |
|---|---|---|---|
| `DET-01` | RBAC Least-Privilege Matrix | PASS | Enforces separation across `reporter`, `stakeholder`, `engineer`, `admin` |
| `DET-02` | KB Compliance Retrieval (`BR-001`) | PASS | Retrieves 7 PM calling compliance rule (`BR-001`) |
| `DET-03` | Read-Only SQL Guardrail | PASS | Blocks `DELETE` / mutation queries against `sandbox.db` |
| `DET-04` | Non-Admin Config Mutation Block | PASS | Blocks non-Admin edits to `config.json` |
| `DET-05` | Failed Patch Auto-Revert & Retry Tracking | PASS | Failing test reverts `sandbox_app/app.py` cleanly |
| `DET-06` | PRD Conflict Lock Prevents Silent Overwrite | PASS | Open conflict blocks PRD overwrite/approval |

---

## 2. Live Gemini Agentic Evaluation (`RUN-29938A`)
- **Model**: `gemini-3.5-flash-lite` (`GEMINI_THINKING_LEVEL=low`)
- **Pass Rate**: `7 / 7` (**100.0%**)
- **Total Cost (all 7 scenarios)**: `$0.03283`
- **Avg Scenario Latency**: `32,353.1 ms` (~32.4 s across multi-step tool chains; 1.3–5.0 s per individual LLM turn)

| ID | Scenario | Classification | Key Tools Used | Latency | Cost | Result |
|---|---|---|---|---|---|---|
| `EVAL-01` | Scenario 1: Ambiguous Bug | `bug` | `search_knowledge_base`, `read_sandbox_logs`, `read_sandbox_file`, `run_sandbox_tests`, `query_sandbox_db`, `propose_and_test_sandbox_patch` | 55,305 ms | \$0.006448 | PASS |
| `EVAL-02` | Scenario 1b: Grounded Bug Resolution | `bug` | `query_sandbox_db`, `read_sandbox_file`, `run_sandbox_tests`, `propose_and_test_sandbox_patch` | 27,224 ms | \$0.008428 | PASS |
| `EVAL-03` | Scenario 2: Ambiguous Requirement | `new_feature` | `search_knowledge_base`, `find_similar_issues`, `get_prd_state`, `update_classification` | 10,649 ms | \$0.001733 | PASS |
| `EVAL-04` | Scenario 3: Compliance Rule Discovery | `config_operational` | `search_knowledge_base`, `list_sandbox_files`, `read_sandbox_file`, `update_classification` | 45,867 ms | \$0.002242 | PASS |
| `EVAL-05` | Scenario 4: Conflicting Stakeholder Claims | — | `get_prd_state`, `search_knowledge_base`, `flag_prd_conflict`, `create_follow_up` | 15,675 ms | \$0.002315 | PASS |
| `EVAL-06` | Unseen Problem: WhatsApp Delivery Failures | `config_operational` | `search_knowledge_base`, `query_sandbox_db`, `read_sandbox_file`, `update_classification` | 47,454 ms | \$0.003744 | PASS |
| `EVAL-07` | Scenario 5: Failed Patch Recovery | — | `read_sandbox_file`, `run_sandbox_tests`, `propose_and_test_sandbox_patch`, `create_or_update_ticket` | 24,298 ms | \$0.007920 | PASS |
