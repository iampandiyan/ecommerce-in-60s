"""Small helpers shared by the demo and the tests."""
from __future__ import annotations

import json
import os
from pathlib import Path

from elasticsearch import Elasticsearch

ES_URL = os.environ.get("ES_URL", "http://localhost:9200")
DATA = Path(__file__).resolve().parent / "data"
PREFIX = "demo_"


def client() -> Elasticsearch:
    return Elasticsearch(ES_URL, request_timeout=30)


def guard(name: str) -> str:
    """Refuse to touch any index that does not start with demo_ (protects your real indexes)."""
    if not name.startswith(PREFIX):
        raise ValueError(f"this demo only touches indexes starting with '{PREFIX}', not '{name}'")
    return name


def load_products() -> list[dict]:
    return json.loads((DATA / "products.json").read_text(encoding="utf-8"))


def mapping(vector_field: str, dims: int) -> dict:
    """Product fields plus ONE dense_vector field. The field name carries the model name and size,
    so a different model later gets a different field and the two never mix."""
    return {
        "dynamic": "strict",
        "properties": {
            "id": {"type": "keyword"},
            "name": {"type": "text", "analyzer": "english"},
            "brand": {"type": "text"},
            "category": {"type": "keyword"},
            "description": {"type": "text", "analyzer": "english"},
            "priceMinor": {"type": "long"},      # money is whole paise, never a float
            vector_field: {"type": "dense_vector", "dims": dims, "index": True, "similarity": "cosine",
                           "index_options": {"type": "int8_hnsw"}},
        },
    }
