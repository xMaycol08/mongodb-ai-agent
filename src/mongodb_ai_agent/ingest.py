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

PIPELINE_VERSION = 3  # Súbelo al cambiar la limpieza o la fragmentación.
CHUNK_CHARS = 1200
MAX_CODE_CHARS = 1500
MAX_CHUNKS_PER_PAGE = 80
# Listas de enlaces: puntúan alto en las búsquedas y no responden nada.
LINK_SECTIONS = {"learn more", "see also", "next steps", "additional resources", "learn by watching"}
FENCE = re.compile(r"^[ \t]*(`{3,})[^\n]*\n.*?^[ \t]*\1[ \t]*$", re.M | re.S)

# En «Key Concepts», cada término es un párrafo corto sin puntuación seguido de su definición.
TERM = re.compile(r"(?:^|\n\n)(\w[\w \-]{1,40})\n\n(?=[A-Z])")

# La documentación repite cada ejemplo por lenguaje; se conservan mongosh, consola y Python.
OTHER_LANGUAGES = {
    "c", "cpp", "csharp", "go", "java", "kotlin", "php", "ruby", "rust", "scala", "swift", "typescript", "xml",
}  # fmt: skip

splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_CHARS, chunk_overlap=0)


def useful_code(fence: re.Match[str]) -> str:
    language = re.match(r"\s*`+\s*([\w+#]*)", fence.group(0)).group(1).lower()
    return "" if len(fence.group(0)) > MAX_CODE_CHARS or language in OTHER_LANGUAGES else fence.group(0)


def split_blocks(text: str) -> list[str]:
    """Párrafos y bloques de código; el código es una unidad y nunca se parte."""
    blocks: list[str] = []
    position = 0
    for match in FENCE.finditer(text):
        blocks += re.split(r"\n\s*\n", text[position : match.start()])
        blocks.append(match.group(0))
        position = match.end()
    blocks += re.split(r"\n\s*\n", text[position:])
    return [b.strip("\n") for b in blocks if b.strip()]


def is_code(block: str) -> bool:
    return block.lstrip().startswith("```")


def clean_markdown(raw: str) -> str:
    """Quita navegación, enlaces, código que no se usa y los párrafos repetidos por las pestañas."""
    text = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    text = re.sub(r"^> (This page location|For the complete).*$", "", text, flags=re.M)
    text = FENCE.sub(useful_code, text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\((?:https?:|/|#)[^)]*\)", r"\1", text)

    seen: set[str] = set()
    kept = []
    for block in split_blocks(text):
        if block.startswith("| "):  # Las pestañas repiten tablas casi iguales: basta con las filas nuevas.
            rows = [r for r in block.splitlines() if r not in seen]
            seen.update(r for r in rows if not r.startswith("| ---"))
            if not any(r.startswith("| ") and not r.startswith("| ---") for r in rows):
                continue
            block = "\n".join(rows)
        key = re.sub(r"[\s*\-]+", " ", block).strip()
        if key and (key not in seen or block.startswith("#")):
            seen.add(key)
            kept.append(block)
    return "\n\n".join(kept)


def page_title(markdown: str) -> str:
    match = re.search(r"^# (.+)$", markdown, re.M)
    return match.group(1).replace("`", "").strip() if match else "MongoDB Documentation"


def split_definitions(body: str) -> list[tuple[str, str]]:
    """Pares (término, definición): juntos en un fragmento, el vector no representa a ninguno."""
    _, *pieces = TERM.split(body)
    return [(term, text.strip()) for term, text in zip(pieces[::2], pieces[1::2])]


def is_link_list(text: str) -> bool:
    """«Para saber más, consulta:» y una lista de títulos: se parece a cualquier pregunta y no responde nada."""
    prose = [b for b in split_blocks(text) if not re.match(r"\s*(?:[-*] |\*\*See also)", b)]
    return len(text) < 600 and all(re.search(r"\bsee\b[^.]*:$", b.strip()) for b in prose)


def pack_blocks(blocks: list[str]) -> list[str]:
    """Une bloques hasta el tamaño del fragmento; el código viaja con la frase que lo presenta."""
    chunks: list[list[str]] = [[]]
    for block in blocks:
        pieces = [block] if is_code(block) else splitter.split_text(block)
        for piece in pieces:
            current = chunks[-1]
            if current and sum(map(len, current)) + len(piece) > CHUNK_CHARS:
                introduces = is_code(piece) and len(current) > 1 and not is_code(current[-1]) and len(current[-1]) < 400
                chunks.append([current.pop()] if introduces else [])
            chunks[-1].append(piece)
    return ["\n\n".join(chunk) for chunk in chunks if chunk]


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
        result += [{"section": name, "text": part} for part in pack_blocks(split_blocks(body)) if not is_link_list(part)]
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
    parts = split_page(markdown)
    digest = hashlib.sha256(f"{PIPELINE_VERSION}\n{title}\n{parts}".encode()).hexdigest()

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
