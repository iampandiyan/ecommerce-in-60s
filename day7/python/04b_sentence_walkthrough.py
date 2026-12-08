"""Lesson 4b (Search Admin): ONE SENTENCE, THROUGH THE MAPPING. What is stored, and which searches match?

Two indexes get the SAME two products:
   guide_walk_english   our mapping from schema.py (english analyzer: stems, drops 's, folds accents, synonyms at search time)
   guide_walk_standard  the lazy default (standard analyzer: lowercases and splits, nothing more)
Then the same searches run against both, so you can SEE what the analyzer changes.
REST:  PUT /guide_walk_standard {...}   POST /_analyze   POST /guide_walk_english/_search
Run:  python 04b_sentence_walkthrough.py
"""
from common import client, guard
from schema import MAPPING, SETTINGS

es = client()
ENGLISH, STANDARD = guard("guide_walk_english"), guard("guide_walk_standard")
DOCS = {"1": "Men's Waterproof Rain-Jacket, 20% OFF!", "2": "Café Wireless Earphones"}

for name in (ENGLISH, STANDARD):
    if es.indices.exists(index=name):
        es.indices.delete(index=name)
es.indices.create(index=ENGLISH, settings=SETTINGS, mappings={**MAPPING, "dynamic": "false"})
es.indices.create(index=STANDARD, settings={"number_of_shards": 1, "number_of_replicas": 0},
                  mappings={"properties": {"name": {"type": "text", "analyzer": "standard", "fields": {"keyword": {"type": "keyword"}}}}})
for name in (ENGLISH, STANDARD):
    for _id, text in DOCS.items():
        es.index(index=name, id=_id, document={"name": text})
    es.indices.refresh(index=name)

print("STEP 1: what does each field STORE? (this is the inverted index: token -> which documents)")
for _id, text in DOCS.items():
    print(f'\n  "{text}"')
    for label, index, field in (("english  name        ", ENGLISH, "name"), ("english  name.keyword", ENGLISH, "name.keyword"),
                                ("english  name.sayt   ", ENGLISH, "name.sayt"), ("standard name        ", STANDARD, "name")):
        tokens = [t["token"] for t in es.indices.analyze(index=index, field=field, text=text)["tokens"]]
        print(f"    {label} -> {tokens}")

print("\nSTEP 2: the same searches against both. Y = found the document, - = nothing")
SEARCHES = [
    ("match  'jackets' (plural)",       {"match": {"name": "jackets"}}),
    ("match  'rain jackets' (OR)",      {"match": {"name": "rain jackets"}}),
    ("match  'rain jackets' (AND)",     {"match": {"name": {"query": "rain jackets", "operator": "and"}}}),
    ("phrase 'rain jacket'",            {"match_phrase": {"name": "rain jacket"}}),
    ("phrase 'jacket rain' (reversed)", {"match_phrase": {"name": "jacket rain"}}),
    ("match  'Waterproof' (capital W)", {"match": {"name": "Waterproof"}}),
    ("match  'mens'",                   {"match": {"name": "mens"}}),
    ("match  'cafe' (no accent)",       {"match": {"name": "cafe"}}),
    ("match  'earphone' (singular)",    {"match": {"name": "earphone"}}),
    ("match  'jaket' (typo)",           {"match": {"name": "jaket"}}),
    ("match  'jaket' + fuzziness AUTO", {"match": {"name": {"query": "jaket", "fuzziness": "AUTO"}}}),
    ("term   name.keyword = full text", {"term": {"name.keyword": DOCS["1"]}}),
    ("term   name.keyword = 'rain'",    {"term": {"name.keyword": "rain"}}),
    ("match  name.sayt 'waterp'",       {"match": {"name.sayt": "waterp"}}),
]
print(f"\n  {'search':<34} {'english':<10} {'standard':<10}")
for label, query in SEARCHES:
    row = []
    for index in (ENGLISH, STANDARD):
        try:
            if index == STANDARD and "sayt" in str(query):
                row.append("n/a")                                 # the standard index has no name.sayt field at all
                continue
            ids = [h["_id"] for h in es.search(index=index, query=query)["hits"]["hits"]]
            row.append("Y " + ",".join(ids) if ids else "-")
        except Exception:
            row.append("error")
    print(f"  {label:<34} {row[0]:<10} {row[1]:<10}")

print("""
HOW TO READ IT   (Y 1 = found document 1, Y 2 = found document 2, - = nothing, n/a = that index has no such field)
  'jackets'        english stems jackets -> jacket (both when storing and when searching) so it matches; standard keeps the plural 'jackets'.
  'rain jackets'   with the default OR, ONE matching word is enough, so standard still finds doc 1 through 'rain'. With AND (both words) only english matches.
  phrase           words must be next to each other, in order: 'rain jacket' yes, reversed no (the hyphen in Rain-Jacket is not a barrier).
  'Waterproof'     both analyzers lowercase the QUERY as well as the stored text, so a capital letter never matters in a text field.
  'mens'           the english stemmer cuts a trailing s, so 'mens' and "Men's" both become 'men' (a happy accident; stemmers are rough). Standard stored men's.
  'cafe'           english folds the accent (Café -> cafe) so it matches; standard stored 'café' and misses.
  'earphone'       english stems earphones -> earphon, and the query the same way, so the singular matches.
  'jaket'          a typo matches nothing until you ask for fuzziness (edit distance).
  name.keyword     the WHOLE original text is ONE token: only the exact full string matches, never a piece of it.
  name.sayt        edge ngrams were stored (wa, wat, wate ...) so a half-typed word matches.""")
for name in (ENGLISH, STANDARD):
    es.indices.delete(index=name)
