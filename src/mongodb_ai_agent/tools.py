"""Herramientas que el modelo puede invocar. Cada una devuelve texto y las fuentes reales usadas."""

import difflib
import re
from itertools import zip_longest
from typing import Annotated, TypedDict

from langchain_core.tools import tool
from pydantic import Field

from . import db
from .retrieval import Passage, relevant_passages, with_context

MAX_PAGE_CHARS = 9000
NOTHING_FOUND = "No documentation was found for this question."


class Source(TypedDict):
    title: str
    section: str
    url: str
    text: str
    score: float | None


COMPARISON = re.compile(
    r"(?:differences? between|compar(?:e|ing|ison (?:of|between))) (.+?) (?:and|with|to|vs\.?|versus) (.+)|(.+?) (?:vs\.?|versus) (.+)",
    re.I,
)


def expand_query(query: str) -> list[str]:
    """Una comparación se busca concepto por concepto: junta, la consulta no se parece a ninguno."""
    match = COMPARISON.search(query)
    if not match:
        return [query]
    return [f"what is {part.strip(' ?.')}" for part in match.groups() if part]


def merge_results(results: list[list[Passage]], limit: int) -> list[Passage]:
    """Intercala los resultados de varias búsquedas, sin repetir, para que todas estén representadas."""
    merged: list[Passage] = []
    seen = set()
    for passage in (p for group in zip_longest(*results) for p in group if p is not None):
        key = (passage["url"], passage["section"], passage["text"])
        if key not in seen:
            seen.add(key)
            merged.append(passage)
    return merged[:limit]


@tool(response_format="content_and_artifact")
def search_docs(
    query: Annotated[
        str,
        Field(
            min_length=2,
            max_length=300,
            description=(
                "Search query. ALWAYS write it in English, translating the user's words by meaning, "
                "e.g. 'respaldar una base de datos' -> 'backup a database'."
            ),
        ),
    ],
) -> tuple[str, list[Source]]:
    """Semantic search over the official MongoDB documentation. Use it for any question about
    MongoDB, Atlas, vector search, embeddings, RAG, AI agents, performance, indexes or data modeling."""
    passages = with_context(query, merge_results([relevant_passages(q) for q in expand_query(query)], limit=6))
    if not passages:
        return NOTHING_FOUND, []
    return "", [
        Source(title=p["title"], section=p["section"], url=p["url"], text=p["text"], score=p["score"])
        for p in passages
    ]


@tool(response_format="content_and_artifact")
def get_page(
    title: Annotated[
        str, Field(min_length=2, max_length=200, description="Title of the documentation page, in English.")
    ],
) -> tuple[str, list[Source]]:
    """Read one full documentation page. Use it only when the user asks to summarize or read a page."""
    titles = {p["title"].lower(): p["_id"] for p in db.pages().find({}, {"title": 1})}
    match = difflib.get_close_matches(title.lower(), titles, n=1, cutoff=0.7)
    page_id = titles[match[0]] if match else None
    if page_id is None:
        nearest = relevant_passages(title)
        page_id = nearest[0]["page_id"] if nearest else None
    page = db.pages().find_one({"_id": page_id}) if page_id else None
    if page is None:
        return NOTHING_FOUND, []
    body = page["body"][:MAX_PAGE_CHARS]
    return "", [Source(title=page["title"], section="", url=page["url"], text=body, score=None)]


@tool(response_format="content_and_artifact")
def list_topics() -> tuple[str, list[Source]]:
    """List the titles of all indexed documentation pages, grouped by topic. Use it only when the user
    asks what topics or pages are available."""
    groups: dict[str, list[str]] = {}
    for page in db.pages().find({}, {"title": 1, "category": 1}).sort("_id", 1):
        groups.setdefault(page["category"], []).append(page["title"])
    return "\n".join(f"{category}: {'; '.join(titles)}" for category, titles in groups.items()), []


@tool
def just_chat() -> str:
    """Use it only for greetings, thanks, questions about you, questions about what was said in this
    conversation, or messages unrelated to technology (sports, cooking, geography...)."""
    return ""  # Nunca se ejecuta: solo le da al modelo la opción explícita de no consultar nada.


TOOLS = [search_docs, get_page, list_topics]
