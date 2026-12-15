# Elasticsearch for beginners

Video: [Day 7 on LinkedIn](https://lnkd.in/p/gDxaXdqY)

A hands-on guide: install it, design an index, load data, keep it up to date, and search it, in Python, Java and plain REST.

**Start here:** download `ELASTICSEARCH_GUIDE.html` and open it in a browser (GitHub shows only its source). It explains every lesson and contains the code. The folders here are the runnable version.

Tested with Elasticsearch 9.5.6, Python 3.12 (`elasticsearch` 9.x), JDK 21 and Maven 3.9.9, security off, one node.
Every index the code creates starts with `guide_`, and it refuses to touch any other name.

## Run the Python lessons

```
cd python
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python 01_install_check.py          # then 02_..., 03_... in order
python -m pytest -q                 # 18 tests (skipped if Elasticsearch is not running)
```

## Run the Java lessons

```
cd java
mvn -q compile exec:java "-Dexec.mainClass=guide.Step01InstallCheck"     # keep the quotes in PowerShell
mvn test                                                                  # 19 tests (skipped if Elasticsearch is not running)
```

## Another address or port

```
PowerShell:   $env:ES_URL = "http://localhost:9250"
bash / zsh:   export ES_URL=http://localhost:9250
```

## Layout

| Folder | What |
|---|---|
| `ELASTICSEARCH_GUIDE.html` | the full guide |
| `data/` | 60 made-up products, `products.bulk.ndjson` and `schema.json` (for REST), `products_v2_changes.json` |
| `python/` | `common.py`, `schema.py`, `loader.py`, `toy_embedder.py`, lessons `01_` to `15_`, `test_guide.py` |
| `java/` | `pom.xml`, `src/main/java/guide/` (`Common`, `Loader`, `Step01` to `Step15`, `ToyEmbedder`), `src/test` |
