"""Embeddings locales con Ollama."""

from langchain_ollama import OllamaEmbeddings

from .config import get_settings

# Qwen3-Embedding espera una instrucción en las consultas, no en los documentos.
QUERY_TEMPLATE = (
    "Instruct: Given a question about MongoDB, retrieve documentation passages that answer it\n"
    "Query: {query}"
)


def _client(on_gpu: bool) -> OllamaEmbeddings:
    s = get_settings()
    return OllamaEmbeddings(
        model=s.embedding_model,
        base_url=s.ollama_base_url,
        dimensions=s.embedding_dimensions,
        num_ctx=2048,
        # Las consultas usan la CPU para no expulsar al LLM de la VRAM.
        num_gpu=99 if on_gpu else 0,
        keep_alive=1800,
    )


def _check(vectors: list[list[float]]) -> list[list[float]]:
    expected = get_settings().embedding_dimensions
    for vector in vectors:
        if len(vector) != expected:
            raise ValueError(f"El modelo devolvió {len(vector)} dimensiones; se esperaban {expected}")
    return vectors


def embed_query(query: str) -> list[float]:
    return _check(_client(on_gpu=False).embed_documents([QUERY_TEMPLATE.format(query=query)]))[0]


def embed_documents(texts: list[str]) -> list[list[float]]:
    return _check(_client(on_gpu=True).embed_documents(texts))
