"""Lesson 8 (Catalog Engineer): PARTIAL UPDATE = change a few fields without sending the whole document.

Why it matters: a price change is a tiny edit. You do not re-send (or re-embed) the whole product.
Inside, Elasticsearch still rewrites the document (Lucene segments are immutable), but YOU send only the change.
REST:  POST /idx/_update/ID {"doc":{...}}   {"script":{...}}   {"doc":{...},"doc_as_upsert":true}   POST /idx/_update_by_query
Run:  python 08_partial_update.py
"""
import json

from elasticsearch import ConflictError, NotFoundError

from common import DATA, client, show
from loader import ALIAS, INDEX_V1, build

es = client()
build(es, verbose=False)                                                # fresh, known starting point


def price(pid):
    return es.get(index=ALIAS, id=pid, source_includes=["priceMinor", "inStock", "ratingCount"])["_source"]


# 1) partial doc update
print("before:", price("p001"))
es.update(index=ALIAS, id="p001", doc={"priceMinor": 199900}, refresh=True)
print("after :", price("p001"), "  <- name, brand, description untouched")

# 2) scripted update (Painless): compute the new value on the server, no read-modify-write race
es.update(index=ALIAS, id="p001", script={"lang": "painless", "source": "ctx._source.ratingCount += params.n", "params": {"n": 5}}, refresh=True)
print("script +5 ratingCount:", price("p001"))

# 3) upsert: update if it exists, create if it does not
r = es.update(index=ALIAS, id="p777", doc={"id": "p777", "name": "Upserted Item", "brand": "Test", "category": "home", "description": "x",
                                           "priceMinor": 100, "inStock": True, "ratingCount": 0, "createdAt": "2026-11-04"}, doc_as_upsert=True)
print("upsert new id ->", r["result"])
r = es.update(index=ALIAS, id="p777", doc={"priceMinor": 150}, doc_as_upsert=True)
print("upsert again  ->", r["result"])
es.delete(index=ALIAS, id="p777", refresh=True)

# 4) update a missing document without upsert is an error (the catalogue owns creating documents)
try:
    es.update(index=ALIAS, id="p999", doc={"priceMinor": 1})
except NotFoundError:
    print("update of a missing id -> 404 (never creates)")

# 5) many partial updates in ONE bulk request, from a file of changes
changes = json.loads((DATA / "products_v2_changes.json").read_text(encoding="utf-8"))
ops = []
for c in changes:
    pid, partial = c["id"], {k: v for k, v in c.items() if k not in ("id", "note")}
    ops += [{"update": {"_index": INDEX_V1, "_id": pid}}, {"doc": partial}]
resp = es.bulk(operations=ops, refresh=True)
print("bulk partial updates:", [(i["update"]["_id"], i["update"]["result"]) for i in resp["items"]], "->", price("p002"))

# 6) update_by_query: change every document that matches a query (10% off all footwear)
r = es.update_by_query(index=ALIAS, refresh=True, conflicts="proceed",
                       query={"term": {"category": "footwear"}},
                       script={"lang": "painless", "source": "ctx._source.priceMinor = (long)(ctx._source.priceMinor * 0.9)"})
print(f"update_by_query: updated {r['updated']} footwear docs; p027 price now", price("p027")["priceMinor"], "(was 349900)")

# 7) optimistic concurrency: two people edit the same document
doc = es.get(index=ALIAS, id="p003")
seq, term = doc["_seq_no"], doc["_primary_term"]
es.update(index=ALIAS, id="p003", doc={"priceMinor": 90000}, if_seq_no=seq, if_primary_term=term)        # first writer wins
try:
    es.update(index=ALIAS, id="p003", doc={"priceMinor": 80000}, if_seq_no=seq, if_primary_term=term)    # second used a stale copy
except ConflictError as e:
    print("stale write rejected:", e.info["error"]["type"])

# 8) external versions: ignore events that arrive OUT OF ORDER (a version guard)
es.index(index=ALIAS, id="p004", version=5, version_type="external", document={**es.get(index=ALIAS, id="p004")["_source"], "priceMinor": 100})
try:
    es.index(index=ALIAS, id="p004", version=3, version_type="external", document={**es.get(index=ALIAS, id="p004")["_source"], "priceMinor": 1})
except ConflictError:
    print("older version (3) after newer (5): rejected, p004 price stays", price("p004")["priceMinor"])
