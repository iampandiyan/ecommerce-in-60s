# Semantic search with embeddings: keyword vs meaning vs hybrid

Video: [Day 8 on LinkedIn](https://lnkd.in/p/gub2ERiG)

One small, self-contained demo. A shopper types **"jogging sneakers"**. The product is called **"Cushioned Running Shoes"**. No word is the same, so keyword search finds nothing. Meaning-based search finds it. Hybrid search combines both.

Everything you need is in this folder. It needs only a local Elasticsearch. No API key, no download.

## Run it

You need Python 3.10+ and an Elasticsearch 9.x on `http://localhost:9200` (security off, one node). To use another address:

```
PowerShell:   $env:ES_URL = "http://localhost:9250"
bash / zsh:   export ES_URL=http://localhost:9250
```

```
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python semantic_demo.py             # three scenarios
python semantic_demo.py "rain protection for my bag"      # your own query
python -m pytest -q                 # 9 tests (3 are skipped if Elasticsearch is not running)
```

The demo creates one index called `demo_semantic` and deletes it at the end. It refuses to touch any index whose name does not start with `demo_`.

## What you will see

1. **"jogging sneakers"**: keywords alone return nothing. Meaning alone returns the running shoes. Hybrid returns them too.
2. **"QC-45"** (an exact model number): keywords are exact. Meaning alone blurs the model numbers together. Hybrid keeps the exact product on top. (The cut-off is switched off in this scenario so you can see the blur.)
3. **"zzqxv"** (nonsense): with the similarity cut-off on, nothing comes back; with it off, the five nearest products come back anyway. The cut-off value (0.48) is tuned to this toy: at 0.4 one weak match still gets through. On a large catalogue with a real model, a cut-off is not a guarantee either.

## How it works, in five lines

- An **embedding** is a list of numbers made from a text. Texts with a similar meaning get similar lists (vectors).
- Each product's vector is stored in the **same Elasticsearch document** as its words, in a `dense_vector` field. The field name carries the model name and size (`vec_toyhash_64`), so a different model later gets a different field.
- At search time the query text gets a vector too, and Elasticsearch finds the nearest product vectors (**kNN**).
- **Hybrid** = one request with a `query` (keywords, BM25) and a `knn` clause. Elasticsearch **adds** the two scores. The `boost` on the kNN part decides which side counts more.
- A `similarity` cut-off ignores vector matches that are too weak.

## Important: the toy embedder

`toy_embedder.py` is a hand-made toy. Words in the same hand-written group (for example "jogging" and "running") push the vector the same way. A real embedding model learns this from huge amounts of text and is far better. The numbers you see here are **not** real-model quality; they show the plumbing. To try a real model, see `HYBRID_NOTES.md`.

## Files

| File | What |
|---|---|
| `semantic_demo.py` | The demo: builds the index, runs keyword, meaning and hybrid |
| `toy_embedder.py` | The free toy embedder |
| `common.py` | Elasticsearch client, the `demo_` guard, the index mapping |
| `data/products.json` | 24 made-up products |
| `test_demo.py` | pytest tests |
| `HYBRID_NOTES.md` | Design notes and how to use a real model |
| `requirements.txt` | `elasticsearch` and `pytest` |

Tested with Elasticsearch 9.0.0 (Docker, security off, one node), the `elasticsearch` Python client 9.6.0 and Python 3.12.
