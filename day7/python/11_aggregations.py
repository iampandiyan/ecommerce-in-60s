"""Lesson 11 (Shopper / Analyst): aggregations = counts and numbers over the matching documents. This powers shop "facets".

Think GROUP BY. They work on keyword / number / date fields (fields with doc_values), NOT on analyzed text.
REST:  POST /guide_products/_search {"size":0, "aggs": {"by_cat": {"terms": {"field":"category"}}}}
Run:  python 11_aggregations.py
"""
from common import client, show
from loader import ALIAS, build

es = client()
build(es, verbose=False)      # a fresh, known index, so your scores match the guide (updates and deletes shift scores slightly)


def agg(aggs, query=None, **kw):
    return es.search(index=ALIAS, size=0, query=query, aggs=aggs, **kw)["aggregations"]


def buckets(a):
    return [(b.get("key_as_string", b["key"]), b["doc_count"]) for b in a["buckets"]]


# 1. terms: how many products per category / brand
print("per category:", buckets(agg({"c": {"terms": {"field": "category"}}})["c"]))
print("top 5 brands:", buckets(agg({"b": {"terms": {"field": "brand.keyword", "size": 5}}})["b"]))

# 2. range: price buckets in paise (keyed so the labels are readable)
r = agg({"p": {"range": {"field": "priceMinor", "ranges": [
    {"key": "under Rs 500", "to": 50000}, {"key": "Rs 500-1500", "from": 50000, "to": 150000}, {"key": "over Rs 1500", "from": 150000}]}}})
print("price buckets:", buckets(r["p"]))

# 3. metrics: min / max / avg / sum in one go
show("price stats (paise)", agg({"s": {"stats": {"field": "priceMinor"}}})["s"])

# 4. sub-aggregation: average price INSIDE each category
r = agg({"c": {"terms": {"field": "category"}, "aggs": {"avg_price": {"avg": {"field": "priceMinor"}}}}}, )
print("avg price per category (rupees):", [(b["key"], round(b["avg_price"]["value"] / 100)) for b in r["c"]["buckets"]])

# 5. the same facets, but only over a search ("rain"): facets always reflect the current query
r = agg({"c": {"terms": {"field": "category"}}}, query={"multi_match": {"query": "rain", "fields": ["name", "description"]}})
print("categories among 'rain' results:", buckets(r["c"]))

# 6. date histogram: products added per month
r = agg({"m": {"date_histogram": {"field": "createdAt", "calendar_interval": "month", "format": "yyyy-MM"}}})
print("added per month:", buckets(r["m"]))

# 7. post_filter = multi-select facets (what shops do).
#    The RESULTS are narrowed to outerwear, but the category facet still shows every category,
#    so the shopper can tick a second category. The brand facet is scoped to the chosen category.
resp = es.search(index=ALIAS, size=0, query={"match_all": {}}, post_filter={"term": {"category": "outerwear"}}, aggs={
    "category": {"terms": {"field": "category"}},
    "brand_in_selection": {"filter": {"term": {"category": "outerwear"}}, "aggs": {"b": {"terms": {"field": "brand.keyword"}}}}})
print("\npost_filter hits:", resp["hits"]["total"]["value"], "(only outerwear)")
print("category facet still shows all:", buckets(resp["aggregations"]["category"]))
print("brand facet inside outerwear   :", buckets(resp["aggregations"]["brand_in_selection"]["b"]))
