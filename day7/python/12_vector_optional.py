"""Lesson 12 (OPTIONAL): meaning-based search with vectors (kNN) and HYBRID = keywords + vectors in one request.

Keywords find the words you typed. A vector search finds documents that MEAN something similar
("keep me dry in monsoon" -> rain coat) even when no word is shared.
This lesson uses a TOY embedder (no API key, no download). Its numbers are NOT real-model quality; it only teaches the plumbing.
For real embeddings, replace HashEmbedder with a call to any embedding model, and set `dims` to that model's size.
REST:  PUT mapping {"type":"dense_vector","dims":64,"similarity":"cosine"}     POST _search {"knn": {...}, "query": {...}}
Run:  python 12_vector_optional.py
"""
from common import client, guard, hits, load_products, print_hits
from schema import MAPPING, SETTINGS
from toy_embedder import HashEmbedder, compose_text     # toy model: 64 dimensions, hand-made synonym groups
import copy

es = client()
NAME = guard("guide_vectors")
model = HashEmbedder(dims=64)
FIELD = f"vec_{model.model_key}_{model.dims}"                           # model name + size inside the field name

if es.indices.exists(index=NAME):
    es.indices.delete(index=NAME)
mapping = copy.deepcopy(MAPPING)
mapping["properties"][FIELD] = {"type": "dense_vector", "dims": model.dims, "index": True, "similarity": "cosine",
                                "index_options": {"type": "int8_hnsw"}}      # int8_hnsw: ~4x less memory, small precision loss
es.indices.create(index=NAME, settings=SETTINGS, mappings=mapping)

docs = load_products()
vectors = model.embed([compose_text(d) for d in docs])
es.bulk(operations=[x for d, v in zip(docs, vectors) for x in ({"index": {"_index": NAME, "_id": d["id"]}}, {**d, FIELD: v})], refresh=True)
print("indexed", es.count(index=NAME)["count"], "products with vectors of", model.dims, "dimensions")


def show(title, **body):
    print_hits(title, es.search(index=NAME, source=["name"], size=5, **body))


for q in ("rain coat", "something to keep me dry in monsoon"):
    print(f'\n##### query: "{q}"')
    v = model.embed([q])[0]
    show("keywords only (BM25)", query={"match": {"name": q}})
    show("vectors only (kNN)", knn={"field": FIELD, "query_vector": v, "k": 5, "num_candidates": 50})
    show("hybrid (both in ONE request; scores are added; knn boost 10)",
         query={"match": {"name": q}}, knn={"field": FIELD, "query_vector": v, "k": 5, "num_candidates": 50, "boost": 10})

print("\nIf the embedding service is down, run the keyword half alone: search should degrade, not fail.")
es.indices.delete(index=NAME)
