"""Estado real de los servicios que usa el agente."""

import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import ollama
import requests
from pymongo.errors import PyMongoError

from . import db
from .config import get_settings
from .embeddings import embed_query


def ollama_status() -> dict[str, Any]:
    settings = get_settings()
    result: dict[str, Any] = {
        "online": False,
        "llm_model": settings.llm_model,
        "llm_installed": False,
        "llm_loaded": False,
        "llm_gpu_percent": None,
        "embedding_model": settings.embedding_model,
        "embedding_installed": False,
    }
    try:
        tags = requests.get(f"{settings.ollama_base_url}/api/tags", timeout=3).json()
        running = requests.get(f"{settings.ollama_base_url}/api/ps", timeout=3).json()
    except (requests.RequestException, ValueError):
        return result
    installed = {m["name"] for m in tags.get("models", [])}
    result |= {
        "online": True,
        "llm_installed": settings.llm_model in installed,
        "embedding_installed": settings.embedding_model in installed,
    }
    for model in running.get("models", []):
        if model["name"] == settings.llm_model:
            result["llm_loaded"] = True
            result["llm_gpu_percent"] = round(100 * model["size_vram"] / model["size"])
    return result


def mongodb_status() -> dict[str, Any]:
    settings = get_settings()
    result: dict[str, Any] = {
        "online": False,
        "latency_ms": None,
        "index_ready": False,
        "pages": None,
        "chunks": None,
    }
    try:
        started = time.perf_counter()
        db.get_client().admin.command("ping")
        result |= {"online": True, "latency_ms": int((time.perf_counter() - started) * 1000)}
        result |= {
            "pages": db.pages().estimated_document_count(),
            "chunks": db.chunks().estimated_document_count(),
        }
        index = next(iter(db.chunks().list_search_indexes(settings.vector_index)), {})
        result["index_ready"] = bool(index.get("queryable"))
    except PyMongoError:
        pass
    return result


def get_status() -> dict[str, Any]:
    with ThreadPoolExecutor(2) as pool:
        ollama, mongodb = pool.submit(ollama_status), pool.submit(mongodb_status)
        return {"ollama": ollama.result(), "mongodb": mongodb.result()}


def load_models() -> None:
    """Pide a Ollama que cargue ambos modelos con las mismas opciones que usa el agente."""
    settings = get_settings()
    state = ollama_status()
    if state["llm_loaded"] or not state["llm_installed"]:
        return
    try:
        requests.post(
            f"{settings.ollama_base_url}/api/generate",
            json={
                "model": settings.llm_model,
                "keep_alive": 1800,
                "options": {"num_ctx": settings.llm_context, "num_gpu": settings.llm_gpu_layers},
            },
            timeout=180,
        )
        embed_query("MongoDB")
    except (OSError, ollama.ResponseError):
        pass  # Es solo una optimización: la pregunta mostrará el error si persiste.
