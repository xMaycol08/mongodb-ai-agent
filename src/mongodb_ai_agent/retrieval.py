"""Búsqueda semántica sobre los fragmentos indexados."""

import re
from collections import Counter
from typing import TypedDict

from . import db
from .config import get_settings
from .embeddings import embed_query

# El fragmento que mejor puntúa suele ser corto; lo que lo explica está justo después en la página.
CONTEXT_CHARS = 12000
CONTEXT_CHUNKS = 4
POOL = 40
PER_SECTION = 2
WANTS_CODE = re.compile(
    r"\b(?:examples?|syntax|code|commands?|snippets?|scripts?|python|pymongo|javascript|mongosh)\b", re.I
)
PYTHON = re.compile(r"\b(?:python|pymongo)\b", re.I)
# El modelo de embeddings entiende «respaldar» como «apoyar». Se excluyen las formas que suelen
# significar eso («qué empresa respalda...», «está respaldado por...»).
BACKUP = re.compile(r"\brespald(?:os?|ar(?:l[oa]s?)?|amos|ando)\b", re.I)


class VectorIndexUnavailable(RuntimeError):
    """El índice no existe o aún no se puede consultar."""


class Passage(TypedDict):
    id: str
    page_id: str
    title: str
    section: str
    url: str
    text: str
    score: float


def clarify(query: str) -> str:
    """Añade el término técnico a una palabra que el modelo de embeddings malinterpreta."""
    return BACKUP.sub(r"\g<0> (backup)", query)


def vector_search(query: str, limit: int | None = None) -> list[Passage]:
    """Fragmentos más parecidos, sin filtrar por puntuación."""
    settings = get_settings()
    k = limit or settings.top_k
    pipeline = [
        {
            "$vectorSearch": {
                "index": settings.vector_index,
                "path": "embedding",
                "queryVector": embed_query(clarify(query)),
                "numCandidates": k * 30,
                "limit": k,
            }
        },
        {
            "$project": {
                "_id": 0,
                "id": "$_id",
                "page_id": 1,
                "title": 1,
                "section": 1,
                "url": 1,
                "text": 1,
                "score": {"$meta": "vectorSearchScore"},
            }
        },
    ]
    found = list(db.chunks().aggregate(pipeline))
    if not found:
        # Con el índice disponible siempre hay vecinos; sin él, Atlas devuelve cero resultados y ningún error.
        raise VectorIndexUnavailable
    return found


def code_for(query: str, passages: list[Passage]) -> list[Passage]:
    """Dos fragmentos con código, de páginas distintas si es posible.

    Si la consulta nombra un operador ($match) o Python, solo sirven los que lo usan.
    """
    operators = re.findall(r"\$\w+", query)
    fence = r"```(?:python|py)\b.*?```" if PYTHON.search(query) else r"```.*?```"
    blocks = [(p, " ".join(re.findall(fence, p["text"], re.S))) for p in passages]
    useful = [p for p, code in blocks if code and all(o in code for o in operators)]
    other_page = [p for p in useful[1:] if p["page_id"] != useful[0]["page_id"]]
    return [*useful[:1], *(other_page or useful[1:])[:1]]


def relevant_passages(query: str) -> list[Passage]:
    """Fragmentos que superan la puntuación mínima, sin llenar la respuesta con una sola sección."""
    settings = get_settings()
    found: list[Passage] = []
    sections: Counter[tuple[str, str]] = Counter()
    for passage in vector_search(query, POOL):
        key = (passage["page_id"], passage["section"])
        if passage["score"] >= settings.min_score and sections[key] < PER_SECTION:
            sections[key] += 1
            found.append(passage)
    # Si se pide código, va primero: sin un ejemplo real a la vista, el modelo se lo inventaría.
    code = code_for(query, found) if WANTS_CODE.search(query) else []
    return [*code, *(p for p in found if p not in code)][: settings.top_k]


def next_ids(chunk_id: str) -> list[str]:
    page, _, position = chunk_id.rpartition("#")
    return [f"{page}#{int(position) + step}" for step in range(1, CONTEXT_CHUNKS + 1)]


def with_context(query: str, passages: list[Passage]) -> list[Passage]:
    """Amplía cada fragmento con los que le siguen en su página, sin repetir ninguno.

    Se añade uno por ronda a cada resultado, para que el presupuesto no lo agote el primero.
    """
    if WANTS_CODE.search(query):
        return passages  # Un ejemplo se entiende solo; lo que le sigue suele ser otra variante.
    used = {p["id"] for p in passages}
    wanted = [i for p in passages for i in next_ids(p["id"]) if i not in used]
    following = {c["_id"]: c for c in db.chunks().find({"_id": {"$in": wanted}}, {"section": 1, "text": 1})}
    expanded = [p.copy() for p in passages]
    section = {p["id"]: p["section"] for p in passages}
    remaining = CONTEXT_CHARS - sum(len(p["text"]) for p in passages)
    open_ids = set(section)
    for step in range(CONTEXT_CHUNKS):
        for passage in expanded:
            if passage["id"] not in open_ids:
                continue
            chunk = following.get(next_ids(passage["id"])[step])
            if chunk is None or chunk["_id"] in used or len(chunk["text"]) > remaining:
                open_ids.discard(passage["id"])
                continue
            used.add(chunk["_id"])
            heading = "" if chunk["section"] == section[passage["id"]] else f"### {chunk['section']}\n\n"
            section[passage["id"]] = chunk["section"]
            passage["text"] += f"\n\n{heading}{chunk['text']}"
            remaining -= len(chunk["text"])
    return expanded
