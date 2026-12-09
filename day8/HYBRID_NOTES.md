# Notes: design choices in hybrid search

## One document, two kinds of search
Words and the vector live in the same document. The product is searchable by words as soon as it is indexed; the vector can be added a little later (for example by a background worker) with a partial update. Until then, only the keyword half matches that product.

## Vector field name carries the model
`vec_<model>_<dims>`, for example `vec_toyhash_64`. Switching to another model means a new field (and a new size), filled by re-embedding, with the old field left alone until you are happy. The model name and size should be settings, not code.

## Scores are added
In one request with both `query` and `knn`, Elasticsearch adds the keyword score and the (boosted) vector score. `VECTOR_WEIGHT` in `semantic_demo.py` is that boost. Tune it on your own queries: too high and exact words lose, too low and meaning adds nothing.
A different way to merge two result lists is reciprocal rank fusion (RRF). Whether it is available depends on your Elasticsearch licence tier; check Elastic's current documentation for your version.

## Why not vectors alone
Vectors blur exact strings such as model numbers and codes. Keywords are exact but blind to meaning. Hybrid covers both.

## The cut-off
`similarity` (cosine) drops vector matches below a value. It helps, but it is not a guarantee. With a large catalogue and a real model, nonsense text can still land near something. Treat it as a known limit and measure it on your own data.

## Money
Prices are whole paise in a `long` field, never floats.

## Using a real embedding model
1. Replace `ToyEmbedder` with a class that has the same `embed(texts) -> list[list[float]]` and `dims`, calling your model's API or a local model.
2. Set `dims` to that model's real size and `model_key` to its name.
3. Keep keys out of the code: read them from an environment variable.
Because the vectors are cosine-compared, whether you normalise them or not does not change the ranking.

## Verified (2026-12-09)
Run against Elasticsearch 9.0.0 in Docker (security off, one node), Python 3.12, `elasticsearch` client 9.6.0: `python -m pytest -q` gave 9 passed, and `python semantic_demo.py` printed the three scenarios as described in the README. The cut-off value 0.48 is tuned to the toy: at 0.4, one nonsense match got through. Not verified: any real embedding model, or large catalogues.
