import json
from uuid import uuid4

import httpx
import ollama
import pytest
from fastapi.testclient import TestClient
from pymongo.errors import AutoReconnect, OperationFailure, ServerSelectionTimeoutError

from mongodb_ai_agent import agent, api, sessions
from mongodb_ai_agent.retrieval import VectorIndexUnavailable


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
        (AutoReconnect("connection closed"), "mongodb_unavailable"),
        (OperationFailure("bad auth: user admin", 8000), "mongodb_unavailable"),
        (ConnectionError("refused"), "ollama_unavailable"),
        (httpx.RemoteProtocolError("peer closed connection"), "ollama_unavailable"),
        (ollama.ResponseError("out of memory", 500), "ollama_error"),
        (httpx.ConnectError("refused"), "ollama_unavailable"),
        (ollama.ResponseError("model not found", 404), "model_missing"),
        (VectorIndexUnavailable(), "index_unavailable"),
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


def test_failure_in_the_middle_of_an_answer(client, monkeypatch):
    def cut(*_):
        yield {"type": "token", "text": "Un índice"}
        raise AutoReconnect("cluster0.secret.mongodb.net")

    monkeypatch.setattr(agent, "stream_turn", cut)
    response = chat(client)
    assert [e["type"] for e in events(response)] == ["token", "error"]
    assert "secret" not in response.text
    # El siguiente intento funciona: no queda nada bloqueado.
    monkeypatch.setattr(agent, "stream_turn", lambda *_: iter([{"type": "done", "elapsed_ms": 1, "cited": []}]))
    assert events(chat(client))[-1]["type"] == "done"


def test_saved_sessions_when_atlas_is_down(monkeypatch):
    def fail(*_):
        raise ServerSelectionTimeoutError("cluster0.secret.mongodb.net")

    monkeypatch.setattr(sessions, "list_recent", fail)
    monkeypatch.setattr(sessions, "exists", fail)
    client = TestClient(api.app, base_url="http://127.0.0.1")
    for path in ("/api/sessions", f"/api/sessions/{uuid4()}"):
        response = client.get(path)
        assert (response.status_code, response.json()) == (503, {"detail": "mongodb_unavailable"})


def test_unexpected_failure_hides_the_details(monkeypatch):
    def fail(*_):
        raise RuntimeError("detalle interno")

    monkeypatch.setattr(sessions, "list_recent", fail)
    client = TestClient(api.app, base_url="http://127.0.0.1", raise_server_exceptions=False)
    response = client.get("/api/sessions")
    assert response.status_code == 500
    assert "detalle" not in response.text


def test_unknown_session(monkeypatch):
    monkeypatch.setattr(sessions, "exists", lambda _: False)
    response = TestClient(api.app, base_url="http://127.0.0.1").get(f"/api/sessions/{uuid4()}")
    assert (response.status_code, response.json()["detail"]) == (404, "session_not_found")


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


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://evil.example"},
        {"Origin": "http://127.0.0.1:5000"},
        {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-site"},
    ],
)
def test_other_websites_cannot_use_the_api(client, monkeypatch, headers):
    monkeypatch.setattr(api, "load_models", lambda: pytest.fail("no debe ejecutarse"))
    assert client.post("/api/warmup", headers=headers).status_code == 403
    assert client.get("/api/sessions", headers=headers).status_code == 403


def test_own_page_can_use_the_api(client):
    headers = {"Origin": "http://127.0.0.1", "Sec-Fetch-Site": "same-origin"}
    assert client.get("/api/health", headers=headers).status_code == 200


def test_oversized_and_unmeasured_bodies_are_rejected(client):
    assert client.post("/api/chat", content=b"x" * 20_000).status_code == 413
    assert client.post("/api/chat", content=iter([b"x"])).status_code == 411


def test_security_headers(client):
    headers = client.get("/api/health").headers
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"


def test_conversations_are_never_sent_to_external_tracing(monkeypatch):
    from langsmith.utils import get_env_var, tracing_is_enabled

    get_env_var.cache_clear()
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "true")
    assert not tracing_is_enabled()
