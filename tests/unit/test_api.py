import json
from uuid import uuid4

import httpx
import ollama
import pytest
from fastapi.testclient import TestClient
from pymongo.errors import ServerSelectionTimeoutError

from mongodb_ai_agent import agent, api, sessions


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(sessions, "touch", lambda *_: None)
    return TestClient(api.app, base_url="http://127.0.0.1")


def chat(client, **overrides):
    body = {"session_id": str(uuid4()), "message": "hola", "language": "es"} | overrides
    return client.post("/api/chat", json=body)


def events(response):
    return [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]


@pytest.mark.parametrize(
    "bad", [{"message": "   "}, {"message": "x" * 2001}, {"language": "fr"}, {"session_id": "../etc"}]
)
def test_invalid_input_is_rejected(client, bad):
    assert chat(client, **bad).status_code == 422


def test_foreign_host_is_rejected():
    assert TestClient(api.app, base_url="http://evil.example").get("/api/status").status_code == 400


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (ServerSelectionTimeoutError("cluster0.secret.mongodb.net"), "mongodb_unavailable"),
        (ConnectionError("refused"), "ollama_unavailable"),
        (httpx.ConnectError("refused"), "ollama_unavailable"),
        (ollama.ResponseError("model not found", 404), "model_missing"),
        (RuntimeError("detalle interno"), "internal_error"),
    ],
)
def test_errors_are_coded_without_details(client, monkeypatch, error, code):
    def fail(*_):
        raise error
        yield

    monkeypatch.setattr(agent, "stream_turn", fail)
    response = chat(client)
    assert events(response) == [{"type": "error", "code": code}]
    assert not api.generation_lock.locked()


def test_second_simultaneous_request_is_told_to_wait(client):
    with api.generation_lock:
        assert events(chat(client)) == [{"type": "error", "code": "busy"}]


def test_warmup_answers_before_loading(client, monkeypatch):
    calls = []
    monkeypatch.setattr(api, "load_models", lambda: calls.append(1))
    assert client.post("/api/warmup").status_code == 202
    assert calls == [1]


def test_titles_are_short():
    assert sessions.make_title("  una   pregunta ") == "una pregunta"
    assert len(sessions.make_title("x" * 500)) == sessions.TITLE_LENGTH
