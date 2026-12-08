"""Lesson 13: the MISTAKES LAB. Break things on purpose, read the error, learn the fix, so it is not scary at work.

Each block prints the real error text from your Elasticsearch.
Run:  python 13_mistakes_lab.py
"""
from elasticsearch import BadRequestError, ConflictError, NotFoundError

from common import client, guard, load_products
from loader import ALIAS, INDEX_V1, build

es = client()
build(es, verbose=False)


def attempt(title, fix, fn):
    try:
        fn()
        print(f"\n[{title}] (no error?)")
    except (BadRequestError, ConflictError, NotFoundError) as e:
        err = e.info["error"] if isinstance(e.info, dict) and "error" in e.info else {"type": type(e).__name__, "reason": str(e)}
        root = (err.get("root_cause") or [err])[0]
        print(f"\n[{title}]\n  status : {e.status_code}\n  type   : {root.get('type')}\n  reason : {str(root.get('reason'))[:160]}\n  FIX    : {fix}")


# 1. wrong type
attempt("1 wrong type", "send the right type, or fix the mapping with a new index",
        lambda: es.index(index=ALIAS, id="x1", document={**load_products()[0], "id": "x1", "priceMinor": "cheap"}))

# 2. unknown field with dynamic: strict
attempt("2 strict mapping rejects an unknown field", "add the field to the mapping first (PUT _mapping), then send it",
        lambda: es.index(index=ALIAS, id="x2", document={**load_products()[0], "id": "x2", "colour": "red"}))

# 3. index already exists
attempt("3 resource_already_exists", "check exists() first, or delete the old index, or use a new name",
        lambda: es.indices.create(index=INDEX_V1))

# 4. version conflict
d = es.get(index=ALIAS, id="p010")
es.update(index=ALIAS, id="p010", doc={"priceMinor": 50000})
attempt("4 version_conflict", "re-read the document (new seq_no) and retry the update",
        lambda: es.update(index=ALIAS, id="p010", doc={"priceMinor": 40000}, if_seq_no=d["_seq_no"], if_primary_term=d["_primary_term"]))

# 5. sort / aggregate on an analyzed text field
attempt("5 sort on a text field", "sort/aggregate on the .keyword subfield (name.keyword) or a keyword field",
        lambda: es.search(index=ALIAS, sort=[{"name": "asc"}]))
attempt("5b aggregate on a text field", "use brand.keyword",
        lambda: es.search(index=ALIAS, size=0, aggs={"b": {"terms": {"field": "brand"}}}))

# 6. results window
attempt("6 max_result_window", "use search_after (or the PIT API) for deep paging, not a bigger window",
        lambda: es.search(index=ALIAS, from_=10000, size=10))

# 7. missing index
attempt("7 index_not_found", "check the name, the alias, and that the load step ran",
        lambda: es.search(index=guard("guide_no_such_index")))

# 8. bad query JSON
attempt("8 unknown query type", "check the spelling; the error names the clause",
        lambda: es.search(index=ALIAS, query={"matchh": {"name": "x"}}))

# 9. yellow status (explanation, no code can fail here)
print("\n[9 yellow cluster] Create an index with number_of_replicas=1 on a ONE-node cluster:")
tmp = guard("guide_yellow_demo")
if es.indices.exists(index=tmp):
    es.indices.delete(index=tmp)
es.indices.create(index=tmp, settings={"number_of_shards": 1, "number_of_replicas": 1})
es.cluster.health(index=tmp, wait_for_status="yellow", timeout="30s")
print("  health:", es.cluster.health(index=tmp)["status"], "(the replica has no 2nd node to live on)")
print(es.cat.shards(index=tmp, v=True, h="index,shard,prirep,state,unassigned.reason"))
es.indices.put_settings(index=tmp, settings={"number_of_replicas": 0})
es.cluster.health(index=tmp, wait_for_status="green", timeout="30s")
print("  FIX    : set replicas to 0 on a single-node dev machine ->", es.cluster.health(index=tmp)["status"])
es.indices.delete(index=tmp)
