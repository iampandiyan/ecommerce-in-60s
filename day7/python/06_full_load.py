"""Lesson 6 (Catalog Engineer): FULL LOAD = put every product into the index, using the bulk API.

One HTTP call per document is slow. _bulk sends many in one request. The reply says, per item, whether it worked,
so one bad document does not stop the rest (and you MUST read the reply, the HTTP status is still 200).
REST:  POST /_bulk   (newline-separated JSON: action line, document line, ...)     POST /idx/_refresh     GET /idx/_count
Run:  python 06_full_load.py
"""
from common import client, load_products, show
from loader import ALIAS, INDEX_V1, bulk_actions, build

es = client()

print("Loading 60 products in batches of 20 ...")
result = build(es, batch_size=20)
show("Result", result)
print("count via alias:", es.count(index=ALIAS)["count"], "(should be 60)")

# --- refresh: why a fresh document may be invisible for a moment -------------------------------------------------
print("\n--- near-real-time search")
doc = {**load_products()[0], "id": "p901", "name": "Brand New Jacket"}
es.index(index=INDEX_V1, id="p901", document=doc)                            # no refresh yet
before = es.count(index=ALIAS, query={"match": {"name": "brand"}})["count"]
es.indices.refresh(index=INDEX_V1)                                           # now it becomes searchable
after = es.count(index=ALIAS, query={"match": {"name": "brand"}})["count"]
print(f"search for 'brand' before refresh: {before}   after refresh: {after}")
print("By default Elasticsearch refreshes about every 1 second on its own. In bulk loads, pass refresh=False and refresh ONCE at the end.")
es.delete(index=INDEX_V1, id="p901", refresh=True)

# --- partial failure: one bad document among good ones -----------------------------------------------------------
print("\n--- one bad document in a bulk request")
good = {**load_products()[1], "id": "p902", "name": "Good Item"}
bad = {**load_products()[1], "id": "p903", "name": "Bad Item", "priceMinor": "free"}      # wrong type
resp = es.bulk(operations=list(bulk_actions(INDEX_V1, [good, bad])), refresh=True)
print("bulk 'errors' flag:", resp["errors"])
for item in resp["items"]:
    action = item["index"]
    print(f"  {action['_id']}: HTTP {action['status']}", action.get("error", {}).get("type", "ok"))
print("Rule: always check resp['errors']; retry or log only the failed items.")
es.bulk(operations=[{"delete": {"_index": INDEX_V1, "_id": "p902"}}], refresh=True)
print("count now:", es.count(index=ALIAS)["count"])
