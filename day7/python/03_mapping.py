"""Lesson 3 (Search Admin): mapping = the type of every field.

Key idea:  text    -> split into words (tokens) and searched by word       ("Rain Jacket" matches "rain")
           keyword -> kept as ONE exact value, for filters, sorting, facets  ("outerwear" matches only "outerwear")
REST:  PUT /guide_mapping_demo {mappings}   PUT /guide_mapping_demo/_mapping {new field}   GET /guide_mapping_demo/_mapping
Run:  python 03_mapping.py
"""
from elasticsearch import BadRequestError

from common import client, guard, show

es = client()
NAME = guard("guide_mapping_demo")
if es.indices.exists(index=NAME):
    es.indices.delete(index=NAME)

es.indices.create(index=NAME, settings={"number_of_shards": 1, "number_of_replicas": 0}, mappings={
    "dynamic": "strict",
    "properties": {
        "name": {"type": "text", "fields": {"keyword": {"type": "keyword"}}},   # multi-field: same value, indexed two ways
        "category": {"type": "keyword"},                                        # exact only
        "priceMinor": {"type": "long"},                                         # paise as whole number, never float
        "inStock": {"type": "boolean"},
        "createdAt": {"type": "date", "format": "yyyy-MM-dd"},
        "internalNote": {"type": "text", "index": False},                       # stored in _source, NOT searchable
        "dimensions": {"properties": {"widthCm": {"type": "float"}, "heightCm": {"type": "float"}}},   # object
    }})

es.index(index=NAME, id="1", refresh=True, document={
    "name": "Rain Jacket", "category": "outerwear", "priceMinor": 249900, "inStock": True, "createdAt": "2026-03-14",
    "internalNote": "supplier X", "dimensions": {"widthCm": 40.5, "heightCm": 60}})

# text vs keyword in action
def count(query):
    return es.count(index=NAME, query=query)["count"]

print("match name 'rain'            ->", count({"match": {"name": "rain"}}), " (text: word match)")
print("term  category 'outerwear'   ->", count({"term": {"category": "outerwear"}}), " (keyword: exact)")
print("term  category 'Outerwear'   ->", count({"term": {"category": "Outerwear"}}), " (keyword is case-sensitive!)")
print("term  name.keyword 'Rain'    ->", count({"term": {"name.keyword": "Rain"}}), " (exact value is 'Rain Jacket')")
print("term  name.keyword 'Rain Jacket' ->", count({"term": {"name.keyword": "Rain Jacket"}}))
print("match internalNote 'supplier'->", end=" ")
try:
    print(count({"match": {"internalNote": "supplier"}}))
except BadRequestError as e:
    print("error:", e.info["error"]["root_cause"][0]["reason"][:90])

# a wrong type is refused
try:
    es.index(index=NAME, id="2", document={"name": "Bad", "priceMinor": "cheap"})
except BadRequestError as e:
    show("Wrong type refused (mapper_parsing_exception)", e.info["error"]["root_cause"][0]["reason"])

# adding a field later is allowed ...
es.indices.put_mapping(index=NAME, properties={"color": {"type": "keyword"}})
print("\nAdded field 'color' to the live index: OK")
# ... changing an existing field's type is NOT
try:
    es.indices.put_mapping(index=NAME, properties={"priceMinor": {"type": "keyword"}})
except BadRequestError as e:
    show("Changing a type is refused", e.info["error"]["root_cause"][0]["reason"])
print("Fix = make a NEW index with the right mapping and reindex into it (lessons 5 and 9).")

es.indices.delete(index=NAME)
