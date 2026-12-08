"""Lesson 9 (Catalog Engineer): REINDEX = copy documents from one index to another (new mapping, new settings, cleanup).

You cannot change an existing field's type. So: create v2 with the new mapping -> _reindex v1 into v2 -> swap the alias.
REST:  POST /_reindex {"source":{"index":"v1"},"dest":{"index":"v2"},"script":{...}}      POST /idx/_delete_by_query
Run:  python 09_reindex.py
"""
import copy

from common import client, guard
from loader import ALIAS, INDEX_V1, build
from schema import MAPPING, SETTINGS

es = client()
build(es, verbose=False)
V2 = guard("guide_products_v2")
if es.indices.exists(index=V2):
    es.indices.delete(index=V2)

# new mapping = old mapping + a rupee price as float, for display
mapping_v2 = copy.deepcopy(MAPPING)
mapping_v2["properties"]["priceRupees"] = {"type": "scaled_float", "scaling_factor": 100}
es.indices.create(index=V2, settings=SETTINGS, mappings=mapping_v2)

# copy, computing the new field on the way. wait_for_completion=True blocks until done (fine for small data).
r = es.reindex(source={"index": INDEX_V1}, dest={"index": V2}, refresh=True, wait_for_completion=True,
               script={"lang": "painless", "source": "ctx._source.priceRupees = ctx._source.priceMinor / 100.0"})
print(f"reindexed: total={r['total']} created={r['created']} failures={len(r['failures'])}")
print("sample v2 doc:", es.get(index=V2, id="p001")["_source"]["priceRupees"], "rupees (priceMinor 249900)")

# delete_by_query on the NEW index only: drop out-of-stock items before going live
r = es.delete_by_query(index=V2, query={"term": {"inStock": False}}, refresh=True)
print("delete_by_query removed", r["deleted"], "out-of-stock docs from v2; v2 now has", es.count(index=V2)["count"], "docs")

# swap: one atomic step, then rollback to leave things as we found them
es.indices.update_aliases(actions=[{"remove": {"index": INDEX_V1, "alias": ALIAS}}, {"add": {"index": V2, "alias": ALIAS}}])
print("alias now points to", list(es.indices.get_alias(name=ALIAS)), "count", es.count(index=ALIAS)["count"])
es.indices.update_aliases(actions=[{"remove": {"index": V2, "alias": ALIAS}}, {"add": {"index": INDEX_V1, "alias": ALIAS}}])
es.indices.delete(index=V2)
print("rolled back and removed v2. alias ->", list(es.indices.get_alias(name=ALIAS)))
