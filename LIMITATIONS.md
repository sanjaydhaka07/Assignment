# Known Limitations & Unresolved Problems

1. **Keyword-Scored Knowledge Retrieval vs. Vector Embeddings**
   - Currently `knowledge.py` uses token-overlap scoring over SQLite. While deterministic, zero-latency, and easy to inspect during evaluation, pure keyword matching can miss synonyms (e.g., "payout discrepancy" vs. "collection numbers"). Future upgrade: hybrid BM25 + `gemini-embedding-001` vector similarity.

2. **Single-Repo Local Sandbox Patching**
   - `propose_and_test_sandbox_patch` stages diffs locally as JSON patch payloads rather than pushing branches to a remote GitHub/GitLab API. Extending it to call GitHub REST APIs is isolated to `tools.py` and `routes/tickets.py`.

3. **Simulated Multi-User Auth (Header/Payload Role Switcher)**
   - RBAC permissions are strictly enforced server-side in `rbac.py`, but user identity/role is passed via request payloads (and switched via the UI role selector) rather than backed by OAuth2/JWT tokens.

4. **Sequential Patch Testing Without Container Isolation**
   - `pytest` runs in a subprocess against `sandbox_app/` using temporary file swap + `try/finally` restore. Under concurrent requests, two simultaneous patch evaluations could collide on disk; a production deployment should execute each candidate patch in an ephemeral git worktree or Docker container.

5. **Static Token Pricing Table**
   - USD cost calculation in `config.py` uses a configurable static rate table (`MODEL_PRICING_PER_1M`) and should be updated if Gemini API pricing tiers change.
