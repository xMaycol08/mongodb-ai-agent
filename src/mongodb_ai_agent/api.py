"""API HTTP local. Uso: python -m mongodb_ai_agent.api"""

import json
import logging
import threading
import time
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

import ollama
import requests
import uvicorn
from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from pymongo.errors import PyMongoError
from starlette.concurrency import iterate_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import agent, sessions
from .config import PROJECT_ROOT
from .retrieval import VectorIndexUnavailable
from .security import LocalOnlyMiddleware
from .status import get_status, load_models

WEB_DIST = PROJECT_ROOT / "web" / "dist"

logger = logging.getLogger("mongodb_ai_agent")


def connect() -> None:
    try:
        agent.get_graph()
    except PyMongoError as error:
        logger.error("Sin conexión inicial con MongoDB: %s", type(error).__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Abre la conexión con Atlas en segundo plano, para que la primera pregunta no la espere."""
    threading.Thread(target=connect, daemon=True).start()
    yield


app = FastAPI(
    title="MongoDB AI Agent",
    lifespan=lifespan,
    openapi_url=None,  # La página de documentación cargaría scripts de un CDN externo.
)
# Solo se aceptan peticiones dirigidas a este equipo (evita ataques de DNS rebinding).
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
app.add_middleware(LocalOnlyMiddleware)

# La GPU atiende una respuesta a la vez.
generation_lock = threading.Lock()


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    session_id: UUID
    message: str = Field(min_length=1, max_length=2000)
    language: agent.Language = "es"


def error_code(error: Exception) -> str:
    """Código estable que la interfaz traduce; el detalle interno nunca sale del servidor."""
    if isinstance(error, VectorIndexUnavailable):
        return "index_unavailable"
    if isinstance(error, PyMongoError):
        return "mongodb_unavailable"
    if isinstance(error, ollama.ResponseError):
        return "model_missing" if error.status_code == 404 else "ollama_error"
    # httpx, usado por el cliente de Ollama, tiene sus propias excepciones de conexión.
    if isinstance(error, (ConnectionError, requests.ConnectionError)) or type(error).__module__.startswith("http"):
        return "ollama_unavailable"
    return "internal_error"


def sse(event: dict[str, Any]) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


def chat_events(request: ChatRequest, cancelled: threading.Event) -> Iterator[str]:
    if not generation_lock.acquire(blocking=False):
        yield sse({"type": "error", "code": "busy"})
        return
    try:
        started = time.time()  # El tiempo mostrado incluye la conexión con Atlas.
        session_id = str(request.session_id)
        sessions.touch(session_id, request.message)
        for event in agent.stream_turn(session_id, request.message, request.language, cancelled, started):
            yield sse(event)
    except Exception as error:
        # Solo el tipo: el mensaje de PyMongo puede incluir datos del clúster.
        logger.error("Fallo al responder: %s", type(error).__name__)
        yield sse({"type": "error", "code": error_code(error)})
    finally:
        generation_lock.release()


async def cancellable(request: ChatRequest) -> AsyncIterator[str]:
    """Si el navegador corta la conexión, detiene la generación y libera la GPU."""
    cancelled = threading.Event()
    events = chat_events(request, cancelled)
    try:
        async for event in iterate_in_threadpool(events):
            yield event
    finally:
        cancelled.set()
        # En otro hilo: cerrar el generador espera a que termine el paso en curso.
        threading.Thread(target=events.close, daemon=True).start()


@app.exception_handler(PyMongoError)
def mongodb_error(_: Request, error: PyMongoError) -> JSONResponse:
    logger.error("Fallo de MongoDB: %s", type(error).__name__)
    return JSONResponse({"detail": "mongodb_unavailable"}, status_code=503)


@app.get("/api/health")
def health() -> dict[str, str]:
    """Respuesta inmediata, sin consultar servicios: identifica a la aplicación en su puerto."""
    return {"app": "mongodb-ai-agent"}


@app.get("/api/status")
def status() -> dict[str, Any]:
    return get_status()


@app.get("/api/sessions")
def list_sessions() -> list[dict[str, Any]]:
    return sessions.list_recent()


@app.get("/api/sessions/{session_id}")
def get_session(session_id: UUID) -> dict[str, Any]:
    if not sessions.exists(str(session_id)):
        raise HTTPException(404, "session_not_found")
    return {"id": str(session_id), "turns": agent.read_turns(str(session_id))}


@app.post("/api/chat")
def chat(request: ChatRequest) -> StreamingResponse:
    return StreamingResponse(
        cancellable(request), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )


@app.post("/api/warmup", status_code=202)
def warmup(tasks: BackgroundTasks) -> dict[str, str]:
    """Carga los modelos en memoria mientras el usuario escribe, para acortar la primera espera."""
    tasks.add_task(load_models)
    return {"status": "accepted"}


# La interfaz compilada se sirve desde el mismo origen; va al final para no tapar /api.
if WEB_DIST.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")


def main() -> None:
    uvicorn.run(app, host="127.0.0.1", port=8010)


if __name__ == "__main__":
    main()
