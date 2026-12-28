import pytest

from mongodb_ai_agent import retrieval


def passage(number, score=0.9, text="prose"):
    return {"id": f"page#{number}", "page_id": "page", "title": "T", "section": f"S{number}", "url": "u", "text": text, "score": score}


@pytest.fixture
def results(monkeypatch):
    def _set(passages):
        monkeypatch.setattr(retrieval, "vector_search", lambda _query, limit=None: passages[: limit or 5])

    return _set


def test_requests_for_code_include_a_passage_with_code(results):
    found = [passage(i, 0.95 - i / 100) for i in range(10)] + [passage(10, 0.84, "```js\nfind()\n```")]
    results(found)
    with_code = retrieval.relevant_passages("example of find")
    assert len(with_code) == 5
    assert with_code[0]["id"] == "page#10"
    assert "page#10" not in [p["id"] for p in retrieval.relevant_passages("what is sharding")]


def test_code_must_use_the_operator_that_was_asked_for(results):
    other, right = passage(1, text="```js\n$match\n```"), passage(2, 0.85, "```js\n$lookup\n```")
    results([other, right])
    assert retrieval.relevant_passages("$lookup example")[0] is right


def test_python_requests_prefer_python_code(results):
    shell, python = passage(1, text="```sh\nls\n```"), passage(2, 0.85, "```python\nimport pymongo\n```")
    results([shell, python])
    assert retrieval.relevant_passages("connect from Python")[0] is python


def test_one_section_does_not_fill_the_results(results):
    results([passage(i, 0.9) | {"section": "Same"} for i in range(6)] + [passage(9, 0.85)])
    assert [p["id"] for p in retrieval.relevant_passages("x")] == ["page#0", "page#1", "page#9"]


def test_weak_passages_are_discarded(results):
    results([passage(1, 0.7), passage(2, 0.6, "```js\n```")])
    assert retrieval.relevant_passages("example of a cake recipe") == []


def test_context_adds_the_following_chunks_once(monkeypatch):
    stored = [
        {"_id": "page#1", "section": "S1", "text": "is a hit"},
        {"_id": "page#2", "section": "Frequency", "text": "definition"},
        {"_id": "page#3", "section": "Frequency", "text": "x" * retrieval.CONTEXT_CHARS},
    ]

    class Chunks:
        def find(self, query, _projection):
            return [c for c in stored if c["_id"] in query["_id"]["$in"]]

    monkeypatch.setattr(retrieval.db, "chunks", Chunks)
    first, second = retrieval.with_context("sharding", [passage(0), passage(1, text="is a hit")])
    assert first["text"] == "prose"  # El siguiente ya es otro resultado.
    assert second["text"] == "is a hit\n\n### Frequency\n\ndefinition"


def test_missing_index_is_not_confused_with_no_results(monkeypatch):
    class Empty:
        def aggregate(self, _pipeline):
            return iter([])

    monkeypatch.setattr(retrieval.db, "chunks", Empty)
    monkeypatch.setattr(retrieval, "embed_query", lambda _q: [0.0])
    with pytest.raises(retrieval.VectorIndexUnavailable):
        retrieval.vector_search("backup")


@pytest.mark.parametrize("query", ["¿Cómo respaldo mi base?", "respaldar MongoDB", "restaurar respaldos"])
def test_backup_words_are_clarified(query):
    assert "(backup)" in retrieval.clarify(query)


@pytest.mark.parametrize(
    "query", ["¿Qué empresa respalda MongoDB?", "Está respaldado por un índice", "backup a database", "¿Qué es un índice?"]
)
def test_other_queries_are_not_changed(query):
    assert retrieval.clarify(query) == query
