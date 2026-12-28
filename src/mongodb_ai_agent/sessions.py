"""Lista de conversaciones. Los mensajes se guardan aparte, en los checkpoints de LangGraph."""

from datetime import UTC, datetime
from typing import Any

from . import db

TITLE_LENGTH = 70


def make_title(question: str) -> str:
    title = " ".join(question.split())
    return title if len(title) <= TITLE_LENGTH else title[: TITLE_LENGTH - 1].rstrip() + "…"


def touch(session_id: str, question: str) -> None:
    """Crea la sesión con la primera pregunta como título, o actualiza su fecha."""
    now = datetime.now(UTC)
    db.sessions().update_one(
        {"_id": session_id},
        {"$set": {"updated_at": now}, "$setOnInsert": {"title": make_title(question), "created_at": now}},
        upsert=True,
    )


def list_recent(limit: int = 50) -> list[dict[str, Any]]:
    cursor = db.sessions().find().sort("updated_at", -1).limit(limit)
    return [
        {"id": s["_id"], "title": s["title"], "updated_at": s["updated_at"].isoformat()} for s in cursor
    ]


def exists(session_id: str) -> bool:
    return db.sessions().count_documents({"_id": session_id}, limit=1) > 0
