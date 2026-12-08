"""Lesson 5 (Search Admin): aliases = a nickname that points at one or more real indexes.

Your app always talks to the nickname ("guide_products"). Behind it you can swap the real index in one atomic step,
so a re-build or mapping change has ZERO downtime. This is the usual way to reindex a live system.
REST:  POST /_aliases {"actions":[{"add":...},{"remove":...}]}     GET /_alias/guide_products
Run:  python 05_aliases.py
"""
from common import client, guard, load_products, show
from schema import MAPPING, SETTINGS

es = client()
ALIAS = guard("guide_products")
V1, V2 = guard("guide_products_v1"), guard("guide_products_v2")
for idx in (V1, V2):
    if es.indices.exists(index=idx):
        es.indices.delete(index=idx)

# 1) v1 holds the first 20 products; the alias points to it
es.indices.create(index=V1, settings=SETTINGS, mappings=MAPPING)
es.bulk(operations=[x for p in load_products()[:20] for x in ({"index": {"_index": V1, "_id": p["id"]}}, p)], refresh=True)
es.indices.put_alias(index=V1, name=ALIAS)
print("alias -> ", list(es.indices.get_alias(name=ALIAS).keys()))
print("count via alias:", es.count(index=ALIAS)["count"])

# 2) build v2 beside it (pretend we changed the mapping) and fill it with all 60
es.indices.create(index=V2, settings=SETTINGS, mappings=MAPPING)
es.bulk(operations=[x for p in load_products() for x in ({"index": {"_index": V2, "_id": p["id"]}}, p)], refresh=True)
print("v2 built; the app still reads v1 (count via alias:", es.count(index=ALIAS)["count"], ")")

# 3) the swap: both actions happen atomically, no moment without an alias
es.indices.update_aliases(actions=[{"remove": {"index": V1, "alias": ALIAS}}, {"add": {"index": V2, "alias": ALIAS}}])
print("after swap -> ", list(es.indices.get_alias(name=ALIAS).keys()), " count:", es.count(index=ALIAS)["count"])

# 4) rollback is the same swap the other way round
es.indices.update_aliases(actions=[{"remove": {"index": V2, "alias": ALIAS}}, {"add": {"index": V1, "alias": ALIAS}}])
print("rolled back -> ", list(es.indices.get_alias(name=ALIAS).keys()), " count:", es.count(index=ALIAS)["count"])

# 5) filtered alias: a saved filter, a 'view'
es.indices.update_aliases(actions=[{"add": {"index": V2, "alias": guard("guide_outerwear_only"), "filter": {"term": {"category": "outerwear"}}}}])
print("filtered alias count:", es.count(index="guide_outerwear_only")["count"], "(only category=outerwear)")

# 6) write alias: with several indexes behind one alias, say which one accepts writes
es.indices.update_aliases(actions=[{"add": {"index": V1, "alias": ALIAS, "is_write_index": False}},
                                   {"add": {"index": V2, "alias": ALIAS, "is_write_index": True}}])
show("alias view", {i: v["aliases"] for i, v in es.indices.get_alias(name=ALIAS).items()})

# clean up (indexes only; aliases die with them)
for idx in (V1, V2):
    es.indices.delete(index=idx)
