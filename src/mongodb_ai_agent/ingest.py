"""Descarga la documentación, la fragmenta, genera embeddings y crea el índice vectorial.

Es repetible: las páginas sin cambios se omiten.
Uso: python -m mongodb_ai_agent.ingest
"""

import hashlib
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import requests
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pymongo.operations import SearchIndexModel

from . import db
from .config import get_settings
from .corpus import CORPUS, DOCS_BASE_URL
from .embeddings import embed_documents

PIPELINE_VERSION = 2  # Súbelo al cambiar la limpieza o la fragmentación.
MAX_CODE_CHARS = 900
MAX_CHUNKS_PER_PAGE = 50
# Listas de enlaces: puntúan alto en las búsquedas y no responden nada.
LINK_SECTIONS = {"learn more", "see also", "next steps", "additional resources", "learn by watching"}
FENCE = re.compile(r"^[ \t]*(`{3,})[^\n]*\n.*?^[ \t]*\1[ \t]*$", re.M | re.S)

# En «Key Concepts», cada término es un párrafo corto sin puntuación seguido de su definición.
TERM = re.compile(r"(?:^|\n\n)(\w[\w \-]{1,40})\n\n(?=[A-Z])")

splitter = RecursiveCharacterTextSplitter(chunk_size=1200, chunk_overlap=120)


def clean_markdown(raw: str) -> str:
    """Quita navegación, enlaces, código muy largo y los párrafos repetidos por las pestañas."""
    text = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    text = re.sub(r"^> (This page location|For the complete).*$", "", text, flags=re.M)
    text = FENCE.sub(lambda m: m.group(0) if len(m.group(0)) <= MAX_CODE_CHARS else "", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\((?:https?:|/|#)[^)]*\)", r"\1", text)

    # Los bloques de código se tratan como una unidad para no partirlos al deduplicar.
    blocks: list[str] = []
    position = 0
    for match in FENCE.finditer(text):
        blocks += re.split(r"\n\s*\n", text[position : match.start()])
        blocks.append(match.group(0))
        position = match.end()
    blocks += re.split(r"\n\s*\n", text[position:])

    seen: set[str] = set()
    kept = []
    for block in blocks:
        key = re.sub(r"[\s*\-]+", " ", block).strip()
        if key and (key not in seen or block.startswith("#")):
            seen.add(key)
            kept.append(block.strip("\n"))
    return "\n\n".join(kept)


def page_title(markdown: str) -> str:
    match = re.search(r"^# (.+)$", markdown, re.M)
    return match.group(1).replace("`", "").strip() if match else "MongoDB Documentation"


def split_definitions(body: str) -> list[tuple[str, str]]:
    """Pares (término, definición): juntos en un fragmento, el vector no representa a ninguno."""
    _, *pieces = TERM.split(body)
    return [(term, text.strip()) for term, text in zip(pieces[::2], pieces[1::2])]


def split_page(markdown: str) -> list[dict]:
    """Divide por secciones y luego por tamaño; cada fragmento recuerda su sección."""
    outside_code = FENCE.sub(lambda m: " " * len(m.group(0)), markdown)
    starts = [m.start() for m in re.finditer(r"^#{1,4} .+$", outside_code, re.M)]
    bounds = [0, *starts, len(markdown)]
    result = []
    for begin, end in zip(bounds, bounds[1:]):
        section = markdown[begin:end].strip()
        if not section:
            continue
        heading = re.match(r"#{1,4} (.+)", section)
        name = heading.group(1).replace("`", "").strip() if heading else ""
        body = section[heading.end() :].strip() if heading else section
        if len(body) < 60 or name.lower().rstrip(":") in LINK_SECTIONS:
            continue
        definitions = split_definitions(body) if name.lower() == "key concepts" else []
        if definitions:
            result += [{"section": f"{name}: {term}", "text": text} for term, text in definitions]
            continue
        result += [{"section": name, "text": part} for part in splitter.split_text(body)]
    return result[:MAX_CHUNKS_PER_PAGE]


def download(path: str) -> str:
    for attempt in range(3):
        try:
            response = requests.get(f"{DOCS_BASE_URL}{path}.md", timeout=60)
            response.raise_for_status()
            response.encoding = "utf-8"
            if "markdown" not in response.headers.get("content-type", ""):
                raise ValueError("la respuesta no es Markdown")
            return response.text
        except requests.RequestException:
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))
    raise AssertionError("inalcanzable")


def ingest_page(category: str, path: str, raw: str) -> tuple[str, int]:
    markdown = clean_markdown(raw)
    title = page_title(markdown)
    digest = hashlib.sha256(f"{PIPELINE_VERSION}\n{markdown}".encode()).hexdigest()

    parts = split_page(markdown)
    stored = db.chunks().count_documents({"page_id": path, "page_hash": digest})
    if parts and stored == len(parts):
        return "sin cambios", stored
    if not parts:
        return "sin contenido", 0

    vectors = embed_documents([f"{title} > {p['section']}\n{p['text']}" for p in parts])
    url = f"{DOCS_BASE_URL}{path}/"
    now = datetime.now(UTC)
    settings = get_settings()
    db.pages().replace_one(
        {"_id": path},
        {"title": title, "url": url, "category": category, "body": markdown, "fetched_at": now},
        upsert=True,
    )
    # Solo se sustituyen los fragmentos de esta página en la colección propia del proyecto.
    db.chunks().delete_many({"page_id": path})
    db.chunks().insert_many(
        {
            "_id": f"{path}#{i}",
            "page_id": path,
            "page_hash": digest,
            "title": title,
            "section": part["section"],
            "url": url,
            "category": category,
            "text": part["text"],
            "embedding": vector,
            "embedding_model": settings.embedding_model,
        }
        for i, (part, vector) in enumerate(zip(parts, vectors))
    )
    return "indexada", len(parts)


def ensure_vector_index(timeout: int = 300) -> None:
    settings = get_settings()
    collection = db.chunks()
    if not list(collection.list_search_indexes(settings.vector_index)):
        collection.create_search_index(
            SearchIndexModel(
                name=settings.vector_index,
                type="vectorSearch",
                definition={
                    "fields": [
                        {
                            "type": "vector",
                            "path": "embedding",
                            "numDimensions": settings.embedding_dimensions,
                            "similarity": "cosine",
                        }
                    ]
                },
            )
        )
        print("Índice vectorial solicitado; esperando a que esté disponible...")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        index = next(iter(collection.list_search_indexes(settings.vector_index)), {})
        if index.get("queryable"):
            print(f"Índice vectorial listo ({index.get('status')}).")
            return
        time.sleep(3)
    raise TimeoutError("El índice vectorial no estuvo disponible a tiempo")


def main() -> None:
    started = time.monotonic()
    db.chunks().create_index("page_id")
    jobs = [(category, path) for category, paths in CORPUS.items() for path in paths]
    failures = []
    total = 0
    with ThreadPoolExecutor(4) as pool:
        futures = [(category, path, pool.submit(download, path)) for category, path in jobs]
        for number, (category, path, future) in enumerate(futures, 1):
            try:
                status, count = ingest_page(category, path, future.result())
            except (requests.RequestException, ValueError) as error:
                failures.append(path)
                status, count = f"ERROR {type(error).__name__}", 0
            total += count
            print(f"[{number:>2}/{len(jobs)}] {status:<13} {count:>3} fragmentos  {path}", flush=True)
    ensure_vector_index()
    print(f"Listo: {total} fragmentos en {time.monotonic() - started:.0f} s; {len(failures)} errores.")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
