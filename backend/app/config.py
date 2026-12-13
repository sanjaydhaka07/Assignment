"""Application configuration, model routing, and cost estimation."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")

GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
GEMINI_PRIMARY_MODEL: str = os.getenv("GEMINI_PRIMARY_MODEL", "gemini-3.5-flash-lite")
GEMINI_FAST_MODEL: str = os.getenv("GEMINI_FAST_MODEL", "gemini-3.5-flash-lite")
GEMINI_THINKING_LEVEL: str = os.getenv("GEMINI_THINKING_LEVEL", "low")

def _resolve_root_path(raw: str) -> Path:
    p = Path(raw)
    return p if p.is_absolute() else (ROOT_DIR / p).resolve()


DATABASE_PATH: Path = _resolve_root_path(os.getenv("DATABASE_PATH", "backend/data/platform.db"))
SANDBOX_DIR: Path = _resolve_root_path(os.getenv("SANDBOX_DIR", "sandbox_app"))
MAX_PATCH_RETRIES: int = int(os.getenv("MAX_PATCH_RETRIES", "2"))

# Approximate USD cost per 1M tokens for observability & cost-awareness tracking
MODEL_PRICING_PER_1M: dict[str, dict[str, float]] = {
    "gemini-4-hydrogen": {"input": 0.50, "output": 2.00},
    "gemini-4-neon": {"input": 1.25, "output": 5.00},
    "gemini-4-carbon": {"input": 2.50, "output": 10.00},
    "gemini-3.5-flash-lite": {"input": 0.10, "output": 0.40},
}


def estimate_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    rates = MODEL_PRICING_PER_1M.get(model, MODEL_PRICING_PER_1M["gemini-4-hydrogen"])
    cost = (input_tokens / 1_000_000.0) * rates["input"] + (output_tokens / 1_000_000.0) * rates["output"]
    return round(cost, 6)
