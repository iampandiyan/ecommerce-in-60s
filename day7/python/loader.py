"""Builds the shared product index so lessons 7-13 can run on their own.

alias  guide_products  ->  index guide_products_v1   (60 products, mapping from schema.py)
"""
from __future__ import annotations

from common import client, guard, load_products
from schema import MAPPING, SETTINGS

ALIAS = guard("guide_products")
INDEX_V1 = guard("guide_products_v1")


def bulk_actions(index: str, docs: list[dict], op: str = "index"):
    """The bulk API is a flat list: an action line, then the document line, then the next action ..."""
    for d in docs:
        yield {op: {"_index": index, "_id": d["id"]}}
        yield d


def build(es=None, batch_size: int = 20, verbose: bool = True) -> dict:
    """Drop and rebuild guide_products_v1 and point the alias at it. Returns {'indexed': n, 'errors': n}."""
    es = es or client()
    if es.indices.exists(index=INDEX_V1):
        es.indices.delete(index=INDEX_V1)
    es.indices.create(index=INDEX_V1, settings=SETTINGS, mappings=MAPPING)
    docs, indexed, errors = load_products(), 0, 0
    for i in range(0, len(docs), batch_size):                       # batches keep each request small
        resp = es.bulk(operations=list(bulk_actions(INDEX_V1, docs[i:i + batch_size])))
        errors += sum(1 for item in resp["items"] if "error" in item["index"])
        indexed += sum(1 for item in resp["items"] if "error" not in item["index"])
        if verbose:
            print(f"  batch {i // batch_size + 1}: sent {len(docs[i:i + batch_size])}, errors so far {errors}")
    es.indices.refresh(index=INDEX_V1)                              # make the new documents searchable NOW
    es.indices.put_alias(index=INDEX_V1, name=ALIAS)
    return {"indexed": indexed, "errors": errors}


def ensure(es=None) -> None:
    """Build the index only if the alias does not exist yet."""
    es = es or client()
    if not es.indices.exists_alias(name=ALIAS):
        build(es, verbose=False)
