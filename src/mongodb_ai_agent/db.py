"""Acceso a MongoDB Atlas."""

from functools import lru_cache

from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

from .config import get_settings


@lru_cache
def get_client() -> MongoClient:
    return MongoClient(
        get_settings().mongodb_uri.get_secret_value(),
        serverSelectionTimeoutMS=8000,
        tz_aware=True,
        appname="mongodb-ai-agent",
    )


def get_db() -> Database:
    return get_client()[get_settings().mongodb_db]


def pages() -> Collection:
    """Páginas completas de la documentación."""
    return get_db()["pages"]


def chunks() -> Collection:
    """Fragmentos con sus embeddings."""
    return get_db()[get_settings().chunks_collection]


def sessions() -> Collection:
    """Metadatos de las conversaciones; los mensajes viven en los checkpoints."""
    return get_db()["sessions"]
