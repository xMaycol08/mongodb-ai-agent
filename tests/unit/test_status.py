import requests
from pymongo.errors import ServerSelectionTimeoutError

from mongodb_ai_agent import status


def full(**mongodb):
    return {
        "ollama": {
            "online": True, "llm_model": "llm", "llm_installed": True, "embedding_model": "emb", "embedding_installed": True,
        },
        "mongodb": {"online": True, "latency_ms": 1, "index_ready": True, "pages": 1, "chunks": 9} | mongodb,
    }  # fmt: skip


def failed(state):
    return [text for passed, text in status.report(state) if not passed]


def test_everything_ready():
    assert failed(full()) == []


def test_missing_index_or_empty_collection_points_to_setup():
    for state in (full(index_ready=False), full(chunks=0)):
        assert "setup.ps1" in failed(state)[0]


def test_missing_model_points_to_setup():
    state = full()
    state["ollama"]["llm_installed"] = False
    assert failed(state) == ["Modelo llm: no está; ejecuta setup.ps1"]


def test_services_down_are_reported_without_details(monkeypatch):
    def refuse(*_args, **_kwargs):
        raise requests.ConnectionError("secret")

    def timeout():
        raise ServerSelectionTimeoutError("cluster0.secret.mongodb.net")

    monkeypatch.setattr(status.requests, "get", refuse)
    monkeypatch.setattr(status.db, "get_client", timeout)
    state = status.get_status()
    assert state["ollama"]["online"] is False
    assert state["mongodb"]["online"] is False
    assert len(failed(state)) == 2
    assert "secret" not in str(state) + str(failed(state))
