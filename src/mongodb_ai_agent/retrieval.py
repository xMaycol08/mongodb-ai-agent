"""Búsqueda semántica sobre los fragmentos indexados."""

from typing import TypedDict

from . import db
from .config import get_settings
from .embeddings import embed_query


class Passage(TypedDict):
    page_id: str
    title: str
    section: str
    url: str
    text: str
    score: float


def vector_search(query: str, limit: int | None = None) -> list[Passage]:
    """Fragmentos más parecidos, sin filtrar por puntuación."""
    settings = get_settings()
    k = limit or settings.top_k
    pipeline = [
        {
            "$vectorSearch": {
                "index": settings.vector_index,
                "path": "embedding",
                "queryVector": embed_query(query),
                "numCandidates": k * 30,
                "limit": k,
            }
        },
        {
            "$project": {
                "_id": 0,
                "page_id": 1,
                "title": 1,
                "section": 1,
                "url": 1,
                "text": 1,
                "score": {"$meta": "vectorSearchScore"},
            }
        },
    ]
    return list(db.chunks().aggregate(pipeline))


def relevant_passages(query: str) -> list[Passage]:
    """Fragmentos que superan la puntuación mínima configurada."""
    minimum = get_settings().min_score
    return [p for p in vector_search(query) if p["score"] >= minimum]
