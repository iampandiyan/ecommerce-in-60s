"""Lesson 2 (Search Admin): create an index, settings, and what `dynamic` does.

An index is like a table. Its SETTINGS say how it is stored (shards, replicas); its MAPPING says what the fields are.
REST:  PUT /guide_demo   {settings, mappings}     DELETE /guide_demo     GET /guide_demo
Run:  python 02_create_index.py
"""
from elasticsearch import BadRequestError

from common import client, guard, show

es = client()
NAME = guard("guide_demo")

if es.indices.exists(index=NAME):                       # safe re-run: start clean
    es.indices.delete(index=NAME)

# 1) The smallest possible index: no mapping at all. Elasticsearch GUESSES field types from the first document.
es.indices.create(index=NAME, settings={"number_of_shards": 1, "number_of_replicas": 0})
es.index(index=NAME, id="1", document={"name": "Rain Jacket", "price": 2499, "tags": ["rain", "jacket"]}, refresh=True)
show("Guessed mapping (dynamic: true is the default)", es.indices.get_mapping(index=NAME)[NAME]["mappings"])
print("Notice: 'name' became text + a .keyword subfield, 'price' became long. Convenient, but a typo like 'pricee' would silently create a new field.")

# 2) The same index with dynamic: strict. Unknown fields are refused.
es.indices.delete(index=NAME)
es.indices.create(index=NAME, settings={"number_of_shards": 1, "number_of_replicas": 0},
                  mappings={"dynamic": "strict", "properties": {"name": {"type": "text"}, "price": {"type": "long"}}})
es.index(index=NAME, id="1", document={"name": "Rain Jacket", "price": 2499}, refresh=True)
try:
    es.index(index=NAME, id="2", document={"name": "Poncho", "pricee": 499})     # typo on purpose
except BadRequestError as e:
    show("Strict mapping rejected the typo", e.info["error"]["root_cause"][0]["reason"])

# 3) Creating an index that exists is an error, not a silent overwrite.
try:
    es.indices.create(index=NAME)
except BadRequestError as e:
    show("Create twice", e.info["error"]["type"])

show("Settings we chose", es.indices.get_settings(index=NAME)[NAME]["settings"]["index"] | {})
es.indices.delete(index=NAME)
print("\nCleaned up guide_demo.")
