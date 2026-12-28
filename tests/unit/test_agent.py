"""El grafo con un modelo guionizado: comprueba el flujo sin red ni GPU."""

from threading import Event

import pytest
from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from pymongo.errors import ServerSelectionTimeoutError

from mongodb_ai_agent import agent, tools


class ScriptedLLM:
    def __init__(self, *replies):
        self.replies = list(replies)
        self.prompts = []

    def bind_tools(self, _tools):
        return self

    def invoke(self, prompt):
        self.prompts.append(prompt)
        return self.replies.pop(0)

    def stream(self, prompt):
        text = self.invoke(prompt).text
        yield from (AIMessageChunk(text[:4]), AIMessageChunk(text[4:]))


def call(name, **args):
    return AIMessage("", tool_calls=[{"name": name, "args": args, "id": f"{name}-{args}"}])


def passage(n, score=0.9):
    return {"page_id": f"p{n}", "title": f"Page {n}", "section": "S", "url": f"https://x/{n}", "text": f"Fact {n}", "score": score}


@pytest.fixture
def run(monkeypatch):
    def _run(*replies, question="¿Pregunta?", passages=None, session="s", cancelled=None):
        llm = ScriptedLLM(*replies)
        monkeypatch.setattr(agent, "get_llm", lambda: llm)
        if passages is not None:
            monkeypatch.setattr(tools, "relevant_passages", passages)
            monkeypatch.setattr(tools, "with_context", lambda _query, found: found)
        events = list(agent.stream_turn(session, question, "es", cancelled))
        return llm, events, agent.read_turns(session)

    graph = agent.build_graph(InMemorySaver())
    monkeypatch.setattr(agent, "get_graph", lambda: graph)
    return _run


def test_search_then_answer_with_real_sources(run):
    llm, events, turns = run(
        call("search_docs", query="backup"),
        AIMessage("Usa mongodump [1], no [7]."),
        passages=lambda q: [passage(1), passage(2)],
    )
    assert [e["type"] for e in events if e["type"] != "token"] == ["tool_start", "tool_end", "done"]
    tool = turns[0]["tools"][0]
    assert tool["status"] == "success"
    assert [(s["number"], s["url"]) for s in tool["sources"]] == [(1, "https://x/1"), (2, "https://x/2")]
    assert turns[0]["cited"] == [1]  # La cita inventada [7] se descarta.
    assert "Fact 1" in llm.prompts[1][-1].text


def test_chat_uses_no_tools_and_remembers(run):
    run(AIMessage(""), AIMessage("¡Hola!"), question="Hola")
    llm, _, turns = run(call("just_chat"), AIMessage("Me saludaste."), question="¿Qué te dije?")
    assert [t["question"] for t in turns] == ["Hola", "¿Qué te dije?"]
    assert turns[1]["tools"] == []
    assert "User: Hola" in llm.prompts[0][0].text
    assert "Hola" in [m.text for m in llm.prompts[1]]


def test_empty_search_is_reformulated_once(run):
    found = {"good": [passage(1)]}
    llm, _, turns = run(
        call("search_docs", query="bad"),
        call("search_docs", query="good"),
        AIMessage("Listo [1]."),
        passages=lambda q: found.get(q, []),
    )
    assert [t["found"] for t in turns[0]["tools"]] == [False, True]
    assert "bad" in llm.prompts[1][0].text


def test_rounds_are_limited(run):
    _, _, turns = run(
        call("search_docs", query="aa"), call("search_docs", query="bb"), AIMessage("No está."), passages=lambda q: []
    )
    assert len(turns[0]["tools"]) == 2
    assert turns[0]["answer"] == "No está."


def test_invalid_tool_calls_become_visible_errors(run):
    _, _, turns = run(call("drop_database"), call("search_docs"), AIMessage("No pude buscar."))
    assert [t["status"] for t in turns[0]["tools"]] == ["error", "error"]


def test_infrastructure_failure_closes_the_tool_event(run, monkeypatch):
    def fail(_query):
        raise ServerSelectionTimeoutError("secret-host")

    llm = ScriptedLLM(call("search_docs", query="backup"))
    monkeypatch.setattr(agent, "get_llm", lambda: llm)
    monkeypatch.setattr(tools, "relevant_passages", fail)
    events = []
    with pytest.raises(ServerSelectionTimeoutError):
        for event in agent.stream_turn("s", "x", "es"):
            events.append(event)
    assert [(e["type"], e.get("status")) for e in events] == [("tool_start", None), ("tool_end", "error")]


def test_stopped_answer_is_saved_as_incomplete(run):
    cancelled = Event()
    cancelled.set()
    _, _, turns = run(AIMessage(""), AIMessage("Hola, ¿en qué te ayudo?"), cancelled=cancelled)
    assert turns[0]["stopped"] is True
    assert turns[0]["answer"] == "Hola"  # Se corta en el primer trozo.


def test_code_missing_from_the_sources_is_flagged(run):
    _, events, turns = run(
        call("search_docs", query="index"),
        AIMessage("Usa `db.c.createIndex()` y `db.c.magicIndex()` [1]."),
        passages=lambda q: [passage(1) | {"text": "Use db.collection.createIndex()."}],
    )
    assert "`magicIndex` no aparece" in turns[0]["answer"]
    assert "`createIndex` no" not in turns[0]["answer"]
    assert any(e["type"] == "token" and "magicIndex" in e["text"] for e in events)


def test_memory_question_lists_what_the_user_asked():
    messages = [HumanMessage("¿Qué es un índice?"), AIMessage("..."), HumanMessage("¿Qué te pregunté?")]
    system = agent.answer_prompt(messages, "es")[0].text
    assert '1. "¿Qué es un índice?"' in system
    assert "Me preguntaste" in system


def test_history_is_bounded_and_drops_old_citations():
    messages = []
    for i in range(50):
        messages += [HumanMessage(f"q{i}"), AIMessage("x" * 500 + " [1, 2]")]
    history = agent.recent_history([*messages, HumanMessage("now")])
    assert history[-1].text == "x" * 500
    assert history[-2].text == "q49"
    assert sum(len(m.text) for m in history) <= agent.HISTORY_CHARS


def test_tool_text_respects_the_budget():
    sources = [{"title": "T", "section": "", "url": "", "text": "y" * 5000, "score": None}] * 4
    assert len(agent.format_sources(sources, 1, 6000)) < 6100


def test_comparisons_mix_both_searches_without_repeats():
    merged = tools.merge_results([[passage(1), passage(2)], [passage(1), passage(3), passage(4)]], limit=3)
    assert [p["page_id"] for p in merged] == ["p1", "p2", "p3"]


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("difference between embedding models and LLMs", ["what is embedding models", "what is LLMs"]),
        ("compare replication and sharding?", ["what is replication", "what is sharding"]),
        ("replica set vs sharded cluster", ["what is replica set", "what is sharded cluster"]),
        ("backup and restore a collection", ["backup and restore a collection"]),
    ],
)
def test_comparisons_are_split(query, expected):
    assert tools.expand_query(query) == expected


def test_label_tables_are_grouped_and_other_tables_kept():
    labels = "| Case | Method |\n| --- | --- |\n| a | X |\n| b | Y |\n| c | X |\n| d | Y |\n"
    assert agent.group_labels(labels) == "Method: X\n- a\n- c\n\nMethod: Y\n- b\n- d\n"
    fields = "| Field | Type |\n| --- | --- |\n| a | int |\n| b | text |\n| c | date |\n| d | bool |\n"
    assert agent.group_labels(fields) == fields
