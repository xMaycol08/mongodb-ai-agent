from mongodb_ai_agent.config import Settings

FAKE_URI = "mongodb://user:s3cret@localhost/"


def make(**kwargs) -> Settings:
    return Settings(_env_file=None, mongodb_uri=FAKE_URI, **kwargs)


def test_uri_is_never_shown():
    assert "s3cret" not in repr(make())
    assert "s3cret" not in str(make().model_dump())


def test_each_embedding_model_gets_its_own_collection():
    default = make().chunks_collection
    assert default == "chunks_qwen3_embedding_0_6b_1024"
    assert make(embedding_model="bge-m3").chunks_collection != default
    assert make(embedding_dimensions=512).chunks_collection != default


def test_ollama_is_local_by_default():
    assert make().ollama_base_url.startswith("http://127.0.0.1")
