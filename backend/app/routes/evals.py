"""AI Evaluation API endpoints."""

from __future__ import annotations

import json
from fastapi import APIRouter, HTTPException

from ..db import get_db
from ..rbac import require_permission

router = APIRouter(prefix="/api/evals", tags=["evals"])


@router.get("")
def list_eval_runs():
    conn = get_db()
    try:
        rows = conn.execute("SELECT * FROM eval_runs ORDER BY created_at DESC LIMIT 20").fetchall()
        runs = []
        for r in rows:
            item = dict(r)
            item["results"] = json.loads(item.pop("results_json", "[]"))
            runs.append(item)
        return {"runs": runs}
    finally:
        conn.close()


@router.post("/run")
def trigger_eval_run(role: str = "engineer", mode: str = "deterministic"):
    require_permission(role, "eval:run")
    from evals.run_evals import run_evaluation_suite

    try:
        return run_evaluation_suite(mode=mode)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Eval run failed: {exc}") from exc
