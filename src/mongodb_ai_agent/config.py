"""Configuración leída de variables de entorno o del archivo .env."""

import re
from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    mongodb_uri: SecretStr
    mongodb_db: str = "mongodb_ai_agent"

    ollama_base_url: str = "http://127.0.0.1:11434"
    llm_model: str = "qwen3:4b-instruct-2507-q4_K_M"
    llm_context: int = 8192
    # Todas las capas en la GPU (3,4 GB de VRAM). Redúcelo si tu GPU tiene menos memoria.
    llm_gpu_layers: int = 99
    embedding_model: str = "qwen3-embedding:0.6b"
    embedding_dimensions: int = 1024

    vector_index: str = "vector_index"
    top_k: int = 5
    # vectorSearchScore con similitud coseno va de 0 a 1; por debajo de esto el fragmento no es útil.
    min_score: float = 0.80
    max_tool_rounds: int = 2

    @property
    def chunks_collection(self) -> str:
        """Una colección por modelo y dimensión: nunca se mezclan vectores distintos."""
        slug = re.sub(r"[^a-z0-9]+", "_", self.embedding_model.lower()).strip("_")
        return f"chunks_{slug}_{self.embedding_dimensions}"


@lru_cache
def get_settings() -> Settings:
    return Settings()
