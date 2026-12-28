"""Pruebas reales contra Atlas y Ollama: pytest -m integration"""

import pytest

from mongodb_ai_agent import db
from mongodb_ai_agent.config import get_settings
from mongodb_ai_agent.corpus import CORPUS
from mongodb_ai_agent.retrieval import relevant_passages, vector_search

pytestmark = pytest.mark.integration


def test_every_page_is_indexed_with_one_embedding_model():
    settings = get_settings()
    expected = {path for paths in CORPUS.values() for path in paths}
    assert expected <= set(db.chunks().distinct("page_id"))
    assert db.chunks().distinct("embedding_model") == [settings.embedding_model]
    wrong_size = {"$expr": {"$ne": [{"$size": "$embedding"}, settings.embedding_dimensions]}}
    assert db.chunks().count_documents(wrong_size) == 0


def test_vector_index_is_queryable():
    index = next(iter(db.chunks().list_search_indexes(get_settings().vector_index)))
    assert index["queryable"] is True


@pytest.mark.parametrize(
    ("question", "categories"),
    [
        ("MongoDB backup best practices", {"backups"}),
        ("¿Cuáles son las mejores prácticas para las copias de seguridad?", {"backups"}),
        pytest.param(
            "¿Cuáles son las mejores prácticas para respaldar MongoDB?",
            {"backups"},
            marks=pytest.mark.xfail(
                strict=True,
                reason="El modelo de embeddings confunde «respaldar» con «apoyar»; conviene buscar en inglés",
            ),
        ),
        ("¿Cómo funciona MongoDB Vector Search?", {"vector-search", "ai"}),
        ("How can I improve MongoDB query performance?", {"performance", "indexes"}),
        ("¿Cómo elijo una shard key?", {"replication-sharding"}),
        ("When should I embed documents instead of referencing them?", {"data-modeling"}),
    ],
)
def test_search_finds_the_right_topic(question, categories):
    results = vector_search(question)
    pages = [p for category in categories for p in CORPUS[category]]
    assert results[0]["page_id"] in pages
    assert [r["score"] for r in results] == sorted((r["score"] for r in results), reverse=True)


def test_unrelated_question_has_no_relevant_passages():
    assert relevant_passages("Receta de ceviche de camarón ecuatoriano") == []
