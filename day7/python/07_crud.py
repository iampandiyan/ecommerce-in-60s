"""Lesson 7 (Catalog Engineer): one document at a time: create, read, replace, delete.

_id is the document's identity. Using YOUR id (the product id) makes writes repeatable: the same write twice = one document.
REST:  PUT /idx/_create/ID    PUT /idx/_doc/ID    GET /idx/_doc/ID    DELETE /idx/_doc/ID
Run:  python 07_crud.py
"""
from elasticsearch import ConflictError, NotFoundError

from common import client, show
from loader import ALIAS, ensure

es = client()
ensure(es)
NEW = {"id": "p950", "name": "Sample Trekking Pole", "brand": "Summit", "category": "fitness",
       "description": "Light folding pole for hikes.", "priceMinor": 129900, "inStock": True, "ratingCount": 0, "createdAt": "2026-11-04"}

if es.exists(index=ALIAS, id="p950"):                                       # start clean if a previous run left it behind
    es.delete(index=ALIAS, id="p950", refresh=True)

r = es.create(index=ALIAS, id="p950", document=NEW)                         # CREATE: fails if the id exists
show("create", {"result": r["result"], "version": r["_version"]})
try:
    es.create(index=ALIAS, id="p950", document=NEW)
except ConflictError as e:
    show("create again", f"HTTP 409 {e.info['error']['type']}")

r = es.index(index=ALIAS, id="p950", document={**NEW, "priceMinor": 119900})  # INDEX: create or REPLACE the whole document
show("index (replace)", {"result": r["result"], "version": r["_version"], "seq_no": r["_seq_no"]})

show("get", es.get(index=ALIAS, id="p950")["_source"]["priceMinor"])
show("get only some fields", es.get(index=ALIAS, id="p950", source_includes=["name", "priceMinor"])["_source"])
print("exists?", es.exists(index=ALIAS, id="p950"))

es.delete(index=ALIAS, id="p950", refresh=True)
try:
    es.get(index=ALIAS, id="p950")
except NotFoundError:
    print("after delete: get -> 404 NotFound")
print("\nNote: index() REPLACES the whole document. To change one field safely use update (lesson 8).")
