"""Knowledge base retrieval and continuous learning from historical data and human feedback."""

from __future__ import annotations

import uuid
from typing import Any

from .db import get_db, utc_now


def search_knowledge_base(query: str, doc_type: str | None = None, limit: int = 6) -> list[dict[str, Any]]:
    """Keyword + relevance-scored search over active KB items (rules, docs, past bugs, PRDs, feedback)."""
    tokens = [t.strip(".,?!:;\"'()[]{}").lower() for t in query.split() if len(t.strip(".,?!:;\"'()[]{}")) >= 2]
    conn = get_db()
    try:
        sql = "SELECT id, doc_type, title, content, tags, source, created_at FROM knowledge_base WHERE is_active = 1"
        params: list[Any] = []
        if doc_type:
            sql += " AND doc_type = ?"
            params.append(doc_type)
        rows = conn.execute(sql, params).fetchall()

        scored: list[tuple[int, dict[str, Any]]] = []
        for row in rows:
            haystack = f"{row['id']} {row['title']} {row['content']} {row['tags']}".lower()
            score = sum(3 if t in row["tags"].lower() or t in row["title"].lower() else 1 for t in tokens if t in haystack)
            if not tokens or score > 0:
                scored.append((score, dict(row)))

        scored.sort(key=lambda item: item[0], reverse=True)
        # If no tokens matched, still return top active business rules / docs so agent has context
        if not scored and rows:
            return [dict(r) for r in rows[:limit]]
        return [item[1] for item in scored[:limit]]
    finally:
        conn.close()


def add_knowledge_entry(
    doc_type: str,
    title: str,
    content: str,
    tags: str,
    source: str,
) -> dict[str, Any]:
    doc_id = f"{doc_type[:3].upper()}-{uuid.uuid4().hex[:6].upper()}"
    now = utc_now()
    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO knowledge_base (id, doc_type, title, content, tags, source, is_active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (doc_id, doc_type, title, content, tags, source, now),
        )
        conn.commit()
        return {
            "id": doc_id,
            "doc_type": doc_type,
            "title": title,
            "content": content,
            "tags": tags,
            "source": source,
            "created_at": now,
        }
    finally:
        conn.close()


def find_similar_issues(query: str, limit: int = 5) -> list[dict[str, Any]]:
    """Search existing tickets & PRDs to detect duplicates or recurring issues."""
    tokens = [t.strip(".,?!:;\"'()[]{}").lower() for t in query.split() if len(t.strip(".,?!:;\"'()[]{}")) >= 3]
    conn = get_db()
    try:
        tickets = conn.execute(
            "SELECT id, title, description, issue_type, status, root_cause, created_at FROM tickets ORDER BY created_at DESC LIMIT 50"
        ).fetchall()
        prds = conn.execute(
            "SELECT id, feature_key, title, problem_statement, status, version, created_at FROM prds ORDER BY created_at DESC LIMIT 30"
        ).fetchall()

        matches: list[dict[str, Any]] = []
        for t in tickets:
            text = f"{t['title']} {t['description']}".lower()
            overlap = sum(1 for tok in tokens if tok in text)
            if overlap >= 2 or (tokens and overlap / max(len(tokens), 1) >= 0.4):
                matches.append({"kind": "ticket", "overlap_score": overlap, **dict(t)})
        for p in prds:
            text = f"{p['feature_key']} {p['title']} {p['problem_statement']}".lower()
            overlap = sum(1 for tok in tokens if tok in text)
            if overlap >= 2 or (tokens and overlap / max(len(tokens), 1) >= 0.4):
                matches.append({"kind": "prd", "overlap_score": overlap, **dict(p)})

        matches.sort(key=lambda m: m["overlap_score"], reverse=True)
        return matches[:limit]
    finally:
        conn.close()
