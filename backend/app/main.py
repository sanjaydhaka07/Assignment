"""FastAPI entrypoint for the Autonomous AI Product & Engineering Agent Platform."""

from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import GEMINI_API_KEY, GEMINI_PRIMARY_MODEL
from .db import init_db
from .routes import chat, evals, observability, prds, tickets


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Autonomous AI Product & Engineering Agent",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(tickets.router)
app.include_router(prds.router)
app.include_router(observability.router)
app.include_router(evals.router)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "model": GEMINI_PRIMARY_MODEL,
        "gemini_key_configured": bool(GEMINI_API_KEY),
    }
