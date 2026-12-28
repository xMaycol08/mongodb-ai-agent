"""API HTTP local. Uso: python -m mongodb_ai_agent.api"""

import json
import logging
import threading
from collections.abc import AsyncIterator, Iterator
from typing import Any
from uuid import UUID

import ollama
import requests
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from pymongo.errors import PyMongoError
from starlette.concurrency import iterate_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import agent, sessions
from .status import get_status

logger = logging.getLogger("mongodb_ai_agent")

app = FastAPI(title="MongoDB AI Agent", docs_url="/api/docs", openapi_url="/api/openapi.json", redoc_url=None)
# Solo se aceptan peticiones dirigidas a este equipo (evita ataques de DNS rebinding).
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

# La GPU atiende una respuesta a la vez.
generation_lock = threading.Lock()


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    session_id: UUID
    message: str = Field(min_length=1, max_length=2000)
    language: agent.Language = "es"


def error_code(error: Exception) -> str:
    """Código estable que la interfaz traduce; el detalle interno nunca sale del servidor."""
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
        session_id = str(request.session_id)
        sessions.touch(session_id, request.message)
        for event in agent.stream_turn(session_id, request.message, request.language, cancelled):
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


def main() -> None:
    uvicorn.run(app, host="127.0.0.1", port=8010)


if __name__ == "__main__":
    main()
