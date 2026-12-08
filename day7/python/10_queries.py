"""Lesson 10 (Shopper / Analyst): the queries you will use 95% of the time.

Two kinds of clause:  QUERY context  = "how well does it match?" -> produces a _score, used for ranking
                      FILTER context = "does it match, yes or no?" -> no score, cached, faster (price, category, stock)
REST:  POST /guide_products/_search {"query": {...}}
Run:  python 10_queries.py
"""
from elasticsearch import BadRequestError

from common import client, print_hits
from loader import ALIAS, INDEX_V1, build

es = client()
build(es, verbose=False)      # a fresh, known index, so your scores match the guide (updates and deletes shift scores slightly)
FIELDS = ["name", "brand", "category", "priceMinor"]


def run(title, query=None, size=5, **kw):
    resp = es.search(index=ALIAS, query=query, size=size, source=kw.pop("source", FIELDS), **kw)
    print_hits(title, resp)
    return resp


# 1. match: analyze the query text, find documents sharing ANY token (OR by default)
run("1a match 'rain jackets'  (OR: 'rain' OR 'jacket', stemmed)", {"match": {"name": "rain jackets"}})
run("1b match 'waterproof jacket' with operator AND (both words)", {"match": {"name": {"query": "waterproof jacket", "operator": "and"}}})
run("1c match with minimum_should_match 2 of 3", {"match": {"name": {"query": "wireless noise headphones", "minimum_should_match": 2}}})

# 2. match_phrase: words must appear next to each other, in order
# (we pin analyzer=name_english so the synonym list from lesson 4 does not widen this demo)
run("2a match_phrase 'rain coat'", {"match_phrase": {"name": {"query": "rain coat", "analyzer": "name_english"}}})
run("2b match 'coat rain' (order ignored)", {"match": {"name": {"query": "coat rain", "operator": "and"}}})
run("2c match_phrase 'coat rain' (wrong order)", {"match_phrase": {"name": {"query": "coat rain", "analyzer": "name_english"}}})

# 3. multi_match: several fields. best_fields = all words in ONE field; cross_fields = words may be spread over fields
run("3a multi_match best_fields AND 'drizzle poncho' (fields name+brand)", {"multi_match": {"query": "drizzle poncho", "fields": ["name", "brand"], "type": "best_fields", "operator": "and", "analyzer": "standard"}})
run("3b multi_match cross_fields AND 'drizzle poncho'", {"multi_match": {"query": "drizzle poncho", "fields": ["name", "brand"], "type": "cross_fields", "operator": "and", "analyzer": "standard"}})
print("   (cross_fields only blends fields that use the SAME analyzer. 'name' and 'brand' differ here, so we pass analyzer=standard; without it: 0 hits.)")
run("3c boosting: name^3 counts triple ('jacket' in name vs description)", {"multi_match": {"query": "jacket", "fields": ["name^3", "description"]}})

# 4. term / terms: EXACT value, no analysis. Use on keyword/number/boolean fields, not on text
run("4a term category=audio", {"term": {"category": "audio"}}, size=3)
run("4b terms category in [bags, fitness]", {"terms": {"category": ["bags", "fitness"]}}, size=3)
run("4c term on a TEXT field with a capital: finds nothing", {"term": {"name": "Rain"}}, size=3)

# 5. range: numbers and dates. Money is paise: 1000 rupees = 100000
run("5 range price 1000..1500 rupees", {"range": {"priceMinor": {"gte": 100000, "lte": 150000}}}, size=20)

# 6. bool: combine clauses.  must = AND and scores | filter = AND, no score | should = optional, adds score | must_not = exclude
run("6 bool: jackets, under Rs 2000, in stock, not Nimbus, prefer 'rain'", {"bool": {
    "must": [{"match": {"name": "jacket"}}],
    "filter": [{"range": {"priceMinor": {"lte": 200000}}}, {"term": {"inStock": True}}],
    "must_not": [{"term": {"brand.keyword": "Nimbus"}}],
    "should": [{"match": {"description": "rain"}}]}})

# 7. fuzzy: tolerate typos (edit distance)
run("7a match 'jaket' without fuzziness", {"match": {"name": "jaket"}})
run("7b match 'jaket' fuzziness AUTO", {"match": {"name": {"query": "jaket", "fuzziness": "AUTO"}}})

# 8. search-as-you-type: name.sayt holds edge ngrams (lesson 4)
run("8a autocomplete 'waterp'", {"match": {"name.sayt": "waterp"}})
run("8b autocomplete 'head'", {"match": {"name.sayt": "head"}})

# 9. synonyms (search analyzer expands the query)
run("9 'poncho' also finds raincoats through shop_synonyms", {"match": {"name": "poncho"}})

# 10. sort and pagination
run("10a sort by price ascending", {"match_all": {}}, sort=[{"priceMinor": "asc"}, {"id": "asc"}], size=3)
run("10b page 2 with from/size (from=3,size=3)", {"match_all": {}}, sort=[{"priceMinor": "asc"}, {"id": "asc"}], size=3, **{"from_": 3})
page1 = es.search(index=ALIAS, query={"match_all": {}}, sort=[{"priceMinor": "asc"}, {"id": "asc"}], size=3, source=FIELDS)
last_sort = page1["hits"]["hits"][-1]["sort"]
run("10c search_after (the cursor from page 1's last hit): next 3", {"match_all": {}}, sort=[{"priceMinor": "asc"}, {"id": "asc"}], size=3, search_after=last_sort)
print("from/size is fine for the first few pages; deep paging uses search_after (from+size is capped at 10,000).")

# 11. highlight: show WHY it matched
resp = es.search(index=ALIAS, query={"match": {"description": "rain"}}, size=3, source=["name"],
                 highlight={"fields": {"description": {}}, "pre_tags": ["<<"], "post_tags": [">>"]})
print("\n=== 11 highlight")
for h in resp["hits"]["hits"]:
    print(" ", h["_source"]["name"], "->", h["highlight"]["description"][0])

# 12. function_score: nudge popular items up (here: ratingCount)
run("12a plain match 'jacket'", {"match": {"name": "jacket"}}, size=4)
run("12b same + popularity nudge", {"function_score": {"query": {"match": {"name": "jacket"}},
    "functions": [{"field_value_factor": {"field": "ratingCount", "modifier": "log1p", "factor": 0.5, "missing": 0}}], "boost_mode": "sum"}}, size=4)

# 13. explain: how was the score built?
exp = es.explain(index=INDEX_V1, id="p001", query={"match": {"name": "waterproof jacket"}})
print("\n=== 13 explain p001 for 'waterproof jacket': total score", round(exp["explanation"]["value"], 3))
for d in exp["explanation"]["details"]:
    print("   ", round(d["value"], 3), d["description"][:90])

# 14. query safety: user text only ever goes in as a VALUE
nasty = 'jacket OR (poncho AND "'
resp = es.search(index=ALIAS, query={"match": {"name": nasty}}, size=3, source=["name"])
print("\n=== 14 user typed:", nasty, "-> match handled it, hits:", resp["hits"]["total"]["value"])
try:
    es.search(index=ALIAS, query={"query_string": {"query": nasty, "fields": ["name"]}})
except BadRequestError:
    print("   the same text in query_string -> 400 parse error (and a way for users to run query syntax). Prefer match / multi_match for user input.")
