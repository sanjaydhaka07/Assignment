# Autonomous AI Product & Engineering Agent (FinCollect Platform)

An end-to-end AI-native product and engineering platform built with **FastAPI**, **Google Gemini (`google-genai` Interactions API)**, **SQLite**, and **React + Vite**, paired with a live **FinCollect Ops & Dialer** sandbox application.

## Prerequisites
- Python 3.11+ (`uv` recommended)
- Node.js 20+ & npm
- A Google Gemini API key (`GEMINI_API_KEY`)

## Quick Setup

### 1. Environment Configuration
```bash
cp .env.example .env
# Edit .env and set GEMINI_API_KEY=your_actual_key
```

### 2. Initialize Sandbox Target App & Run Backend
```bash
# Seed sandbox_app/sandbox.db
cd backend
uv sync
uv run python ../sandbox_app/init_sandbox_db.py

# Run platform tests & deterministic AI evals
uv run pytest tests -v
uv run python evals/run_evals.py deterministic

# Start FastAPI backend on http://127.0.0.1:8000
uv run uvicorn app.main:app --reload --port 8000
```

### 3. Run Frontend Control Plane
```bash
cd frontend
npm install
npm run dev
# Open http://localhost:5173
```

### 4. Run Live LLM Evaluation Suite (requires `GEMINI_API_KEY`)
```bash
cd backend
uv run python evals/run_evals.py llm
```

## Mandatory Demonstration Scenarios Covered
1. **Ambiguous Bug**: *"The collection dashboard is showing incorrect numbers."* -> Clarifies/inspects `sandbox_app/logs/app.log`, `sandbox.db`, `app.py`, detects missing `status = 'SETTLED'` filter, verifies fix with `pytest`, stages PR for Engineer HITL approval.
2. **Ambiguous Requirement**: *"We need AI to improve agent productivity."* -> Challenges assumptions, probes bottlenecks and existing capabilities (`DOC-001`), drafts a structured PRD with acceptance criteria and measurable metrics.
3. **Incorrect Initial Classification**: *"The system is not allowing agents to call customers after 7 PM. Please fix this."* -> Investigates `BR-001` + `config.json` + logs, re-classifies from suspected bug to `config_operational` compliance control, refuses unauthorized override.
4. **Conflicting Information**: Two stakeholders submit contradictory claims (e.g., masked vs. unmasked phone numbers in exported reports) -> `flag_prd_conflict` blocks silent overwrites and pauses for Stakeholder HITL resolution.
5. **Failed Autonomous Resolution**: When a proposed patch fails `pytest`, the sandbox reverts automatically, test failures are fed back for hypothesis revision, and persistent failures escalate with full investigation details.
