"""Conversaciones reales con Qwen3, embeddings locales y Atlas."""

import asyncio
import re
from uuid import uuid4

import pytest

from mongodb_ai_agent import agent, api, db
from mongodb_ai_agent.corpus import CORPUS, DOCS_BASE_URL

pytestmark = pytest.mark.integration


@pytest.fixture
def session():
    session_id = str(uuid4())
    yield session_id
    agent.get_graph().checkpointer.delete_thread(session_id)
    db.sessions().delete_one({"_id": session_id})


def ask(session_id, question, language="es"):
    events = list(agent.stream_turn(session_id, question, language))
    return events, agent.read_turns(session_id)[-1]


def urls(category):
    return {f"{DOCS_BASE_URL}{path}/" for path in CORPUS[category]}


def test_respaldar_reaches_the_backup_documentation(session):
    events, turn = ask(session, "¿Cuáles son las mejores prácticas para respaldar MongoDB?")
    tool = turn["tools"][0]
    assert tool["name"] == "search_docs"
    assert re.search("backup|back(ing)? up", tool["args"]["query"], re.I)
    assert tool["sources"][0]["url"] in urls("backups")
    assert sum(s["url"] in urls("backups") for s in tool["sources"]) >= 3
    assert turn["cited"]
    assert "".join(e["text"] for e in events if e["type"] == "token") == turn["answer"]
    # Cada fuente mostrada existe en la colección.
    for source in tool["sources"]:
        assert db.chunks().count_documents({"url": source["url"], "section": source["section"]}) > 0


def test_comparison_is_built_from_the_documentation(session):
    _, turn = ask(session, "Compara documentos embebidos y referencias en una tabla")
    assert "|--" in turn["answer"].replace(" ", "")
    assert len(turn["cited"]) >= 2


def test_code_follows_the_documented_syntax(session):
    _, turn = ask(session, "Muéstrame un ejemplo de consulta con $vectorSearch")
    code = "".join(re.findall(r"```.*?```", turn["answer"], re.S))
    for field in ("$vectorSearch", "index", "path", "numCandidates", "limit"):
        assert field in code
    # El texto y el vector de consulta son alternativas: nunca van juntos.
    assert ("queryVector" in code) != bool(re.search(r"[\"']?query[\"']?\s*:", code))
    assert "Compruébalo antes de usarlo" not in turn["answer"]


def test_concepts_keep_the_meaning_of_the_documentation(session):
    _, turn = ask(session, "¿Cómo elijo una buena shard key?")
    answer = turn["answer"].lower()
    assert "cardinalidad" in answer and "frecuencia" in answer
    # La frecuencia es de los valores en los datos, no de su uso en las consultas.
    assert not re.search(r"frecuencia[^.\n]{0,80}(?:en|de) (?:las )?consultas", answer)


def test_missing_documentation_is_admitted_without_code(session):
    _, turn = ask(session, "¿Cómo configuro Kubernetes para MongoDB?")
    assert "```" not in turn["answer"]
    assert re.search(r"no (?:se )?encontr|no incluye|no (?:está|aparece)", turn["answer"].lower())


@pytest.mark.parametrize("question", ["¿Cómo respaldo una sola base de datos?", "Quiero hacer un respaldo en Atlas"])
def test_other_ways_to_ask_about_backups(session, question):
    _, turn = ask(session, question)
    assert turn["tools"][0]["sources"][0]["url"] in urls("backups")


def test_page_summary_reads_the_requested_page(session):
    _, turn = ask(session, "Resume la página Change Streams")
    assert turn["tools"][0]["name"] == "get_page"
    assert turn["tools"][0]["sources"][0]["title"] == "MongoDB Change Streams"
    assert "oplog" in turn["answer"] or "tiempo real" in turn["answer"]


def test_closing_the_connection_frees_the_model(session):
    async def cut_after_first_token():
        request = api.ChatRequest(session_id=session, message="Explica el sharding en detalle")
        stream = api.cancellable(request)
        async for event in stream:
            if '"token"' in event:
                break
        await stream.aclose()

    asyncio.run(cut_after_first_token())
    assert api.generation_lock.acquire(timeout=5)
    api.generation_lock.release()


def test_memory_survives_a_new_graph(session):
    ask(session, "¿Qué es un índice TTL?")
    agent.get_graph.cache_clear()
    db.get_client.cache_clear()
    _, turn = ask(session, "¿Qué te pregunté anteriormente?")
    assert "TTL" in turn["answer"]
    assert turn["tools"] == []


def test_answers_in_english_when_selected(session):
    _, turn = ask(session, "How do I choose a shard key?", "en")
    assert turn["tools"][0]["sources"][0]["url"] in urls("replication-sharding")
    assert " the " in turn["answer"]


def test_off_topic_is_declined(session):
    _, turn = ask(session, "Dame una receta de ceviche")
    assert turn["tools"] == []
    assert "MongoDB" in turn["answer"]
