"""Shared helpers for every Python lesson. Read this file first: it is short.

Setup (once):   pip install -r requirements.txt
Point at a different Elasticsearch:   set ES_URL=http://localhost:9250   (PowerShell: $env:ES_URL="http://localhost:9250")
Every index this guide creates starts with "guide_", so it can never clash with your real indexes.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from elasticsearch import Elasticsearch

ES_URL = os.environ.get("ES_URL", "http://localhost:9200")
DATA = Path(__file__).resolve().parent.parent / "data"
PREFIX = "guide_"


def client() -> Elasticsearch:
    return Elasticsearch(ES_URL, request_timeout=30)


def guard(name: str) -> str:
    """Refuse to touch any index that does not start with guide_ (protects real data)."""
    if not name.startswith(PREFIX):
        raise ValueError(f"this guide only touches indexes starting with '{PREFIX}', not '{name}'")
    return name


def load_products() -> list[dict]:
    """The 60 sample products + three extra fields so we can demo booleans, dates and popularity."""
    products = json.loads((DATA / "products.json").read_text(encoding="utf-8"))
    for p in products:
        n = int(p["id"][1:])
        p["inStock"] = n % 7 != 0                        # every 7th product is out of stock
        p["ratingCount"] = (n * 37) % 200                # fake popularity
        p["createdAt"] = f"2026-0{1 + n % 9}-{10 + n % 18}"
    return products


def show(title: str, value) -> None:
    """Print a heading and a value (dicts are pretty-printed)."""
    print(f"\n=== {title}")
    print(json.dumps(value, indent=2, ensure_ascii=False, default=str) if isinstance(value, (dict, list)) else value)


def hits(response) -> list[tuple[str, float | None, str]]:
    """(id, score, name) for each hit: the part of a search response a beginner cares about."""
    return [(h["_id"], h.get("_score"), (h.get("_source") or {}).get("name", "")) for h in response["hits"]["hits"]]


def print_hits(title: str, response) -> None:
    print(f"\n=== {title}  (total {response['hits']['total']['value']}, took {response['took']} ms)")
    for pid, score, name in hits(response):
        print(f"  {pid}  {score if score is None else round(score, 3)!s:>7}  {name}")
