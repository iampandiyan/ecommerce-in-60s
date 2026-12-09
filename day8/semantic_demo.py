"""Keyword vs semantic vs hybrid search, on the same query.

Needs only a local Elasticsearch (default http://localhost:9200; set ES_URL to change). No API key.
Run:  python semantic_demo.py                 (the three scenarios)
      python semantic_demo.py "your own text"  (your own query)

The toy embedder in this folder is hand-made. It is NOT real-model quality. It shows the plumbing.
"""
from __future__ import annotations

import sys

from common import client, guard, load_products, mapping
from toy_embedder import ToyEmbedder, compose_text

INDEX = guard("demo_semantic")
MODEL = ToyEmbedder(dims=64)
VECTOR_FIELD = f"vec_{MODEL.model_key}_{MODEL.dims}"      # model name + size inside the field name
VECTOR_WEIGHT = 10        # boost on the vector side: Elasticsearch ADDS the keyword score and this weighted score
MIN_SIMILARITY = 0.48     # cut-off: vector matches below this cosine similarity are ignored.
                          # Tuned for THIS toy (its 64-number vectors give unrelated products about 0.4);
                          # a real model needs its own value, measured on your own queries.
K = 5


def build_index(es) -> int:
    if es.indices.exists(index=INDEX):
        es.indices.delete(index=INDEX)
    es.indices.create(index=INDEX, settings={"number_of_shards": 1, "number_of_replicas": 0},
                      mappings=mapping(VECTOR_FIELD, MODEL.dims))
    products = load_products()
    vectors = MODEL.embed([compose_text(p) for p in products])
    operations = []
    for product, vector in zip(products, vectors):
        operations.append({"index": {"_index": INDEX, "_id": product["id"]}})
        operations.append({**product, VECTOR_FIELD: vector})
    es.bulk(operations=operations, refresh=True)
    return es.count(index=INDEX)["count"]


def keyword_clause(text: str) -> dict:
    return {"multi_match": {"query": text, "fields": ["name^2", "brand", "description"]}}


def knn_clause(text: str, min_similarity: float | None = None, boost: float | None = None) -> dict:
    clause = {"field": VECTOR_FIELD, "query_vector": MODEL.embed([text])[0], "k": K, "num_candidates": 50}
    if min_similarity is not None:
        clause["similarity"] = min_similarity
    if boost is not None:
        clause["boost"] = boost
    return clause


def search(es, **body) -> list[tuple[str, float, str]]:
    response = es.search(index=INDEX, source=["name"], size=K, **body)
    return [(h["_id"], h["_score"], h["_source"]["name"]) for h in response["hits"]["hits"]]


def show(title: str, rows) -> None:
    print(f"\n  {title}")
    if not rows:
        print("     (no results)")
    for pid, score, name in rows:
        print(f"     {pid}  {score:6.2f}  {name}")


def compare(es, text: str, min_similarity: float | None = MIN_SIMILARITY) -> None:
    print(f'\n##### query: "{text}"')
    show("keywords only (BM25)", search(es, query=keyword_clause(text)))
    show("meaning only (kNN)", search(es, knn=knn_clause(text, min_similarity)))
    show(f"hybrid: one request, both scores added (vector weight {VECTOR_WEIGHT})",
         search(es, query=keyword_clause(text), knn=knn_clause(text, min_similarity, VECTOR_WEIGHT)))


def main() -> None:
    es = client()
    print("indexed", build_index(es), "products, each with a", MODEL.dims, "number vector in the field", VECTOR_FIELD)
    if len(sys.argv) > 1:
        compare(es, " ".join(sys.argv[1:]))
    else:
        print("\n1) Same meaning, different words: keywords find nothing, meaning finds the shoes.")
        compare(es, "jogging sneakers")
        print("\n2) An exact model number: keywords are exact, meaning alone blurs it. Hybrid keeps the exact hit on top (cut-off off here, to show the blur).")
        compare(es, "QC-45", None)
        print("\n3) Nonsense words, cut-off ON vs OFF. Here the cut-off silences it, but only because it was tuned")
        print("   to this toy. On a large catalogue, with a real model, some weak match often still passes.")
        compare(es, "zzqxv", MIN_SIMILARITY)
        compare(es, "zzqxv", None)
    es.indices.delete(index=INDEX)
    print("\ndeleted the demo index")


if __name__ == "__main__":
    main()
