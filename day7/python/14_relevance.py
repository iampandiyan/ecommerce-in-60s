"""Lesson 14 (Shopper / Analyst): RELEVANCE. Why is result A above result B, and how do I change it?

BM25 in plain words. Each matching WORD in a document earns points. More points when:
   the word is RARE across all documents          (idf: 'poncho' is worth more than 'rain' if fewer products contain it)
   the word appears MORE times in this document   (tf, with diminishing returns)
   the field is SHORT                             (length norm: one hit in a 2-word name beats one hit in a 30-word description)
The document's score is the sum over the query words. You can read the maths with the explain API.
REST:  GET /guide_products_v1/_explain/p002 {"query": {...}}        POST _search {"explain": true}
Run:  python 14_relevance.py
"""
from common import client, print_hits
from loader import ALIAS, INDEX_V1, build

es = client()
build(es, verbose=False)      # a fresh, known index, so your scores match the guide (updates and deletes shift scores slightly)


def tree(node, depth=0, limit=3):
    """Print an explanation tree: each line is 'points  what produced them'."""
    print(f"{'  ' * depth}{node['value']:.3f}  {node['description'][:96]}")
    if depth < limit:
        for child in node.get("details", []):
            tree(child, depth + 1, limit)


print("=== A. Read a score: why does 'Denim Jacket' (p005) beat 'Trailwind Waterproof Jacket' (p001) for the query 'jacket'?")
for pid in ("p005", "p001"):
    exp = es.explain(index=INDEX_V1, id=pid, query={"match": {"name": "jacket"}})["explanation"]
    print(f"\n--- {pid}")
    tree(exp, limit=5)
print("""
Same idf (same word), same freq (the word appears once). The difference is inside tf: it divides by a term that grows with the
field length (dl). 'Denim Jacket' has dl=2, 'Trailwind Waterproof Jacket' has dl=3, so the shorter name scores higher.
Short fields concentrate meaning. This is why 'name' ranks well and a long description ranks poorly.
(N counts documents in the index INCLUDING deleted ones that have not been merged away yet, so after many updates your
 numbers drift slightly. Never hard-code scores in tests.)""")

print("\n=== B. Boost: tell Elasticsearch that a hit in the NAME is worth more than a hit in the DESCRIPTION")
for label, fields in (("equal weight", ["name", "description"]), ("name^5", ["name^5", "description"])):
    r = es.search(index=ALIAS, size=4, source=["name"], query={"multi_match": {"query": "cover", "fields": fields}})
    print_hits(f"query 'cover', fields = {fields}  ({label})", r)
print("With equal weight, a Cotton Bedsheet that merely MENTIONS 'cover' in its description outranks the Phone Cover that is NAMED 'cover'.")
print("With name^5 the Phone Cover moves up to 2nd and the bedsheet drops to 3rd. Change one number, re-run, compare: that is tuning.")

print("\n=== C. Filter vs must: both exclude, but only 'must' adds to the score")
cheap = {"range": {"priceMinor": {"lte": 200000}}}
for label, bool_q in (("price range in MUST  ", {"must": [{"match": {"name": "jacket"}}, cheap]}),
                      ("price range in FILTER", {"must": [{"match": {"name": "jacket"}}], "filter": [cheap]})):
    r = es.search(index=ALIAS, size=3, source=["name"], query={"bool": bool_q})
    print(f"  {label}: {[(h['_id'], round(h['_score'], 3)) for h in r['hits']['hits']]}")
print("The range clause as a must adds a constant 1.0 to every score and gets in the way of reading scores; as a filter it is free and cached.")
print("Rule: words the shopper typed -> must/should (they rank). Yes/no conditions (price, stock, category) -> filter.")

print("\n=== D. explain:true on a whole search: every hit carries its own explanation")
r = es.search(index=ALIAS, size=1, source=["name"], explain=True, query={"match": {"name": "waterproof jacket"}})
hit = r["hits"]["hits"][0]
print(f"  top hit {hit['_id']} {hit['_source']['name']}  score {hit['_score']:.3f}")
tree(hit["_explanation"], depth=1, limit=1)
