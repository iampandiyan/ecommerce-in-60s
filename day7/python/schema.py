"""The finished product index definition (settings + mapping) used from lesson 5 onward.
Lessons 2-4 build it up piece by piece; this file is the final result.

Every field has a reason:
  name        text, english analyzer (stems "jackets" -> "jacket")   + .keyword (exact, sort, facets) + .sayt (autocomplete)
  brand       text + keyword                                         search by words AND filter by exact value
  category    keyword                                                only ever filtered/grouped, never searched by words
  description text, english
  priceMinor  long                                                   money is whole paise, never a float
  inStock     boolean, createdAt date, ratingCount integer
"""

SETTINGS = {
    "number_of_shards": 1,        # tiny data: one shard is right (see the guide: shards)
    "number_of_replicas": 0,      # one laptop node: a replica could never be placed, so keep status green
    "analysis": {
        "filter": {
            "shop_synonyms": {"type": "synonym", "synonyms": ["raincoat, rain coat, poncho", "earphones, earbuds, headphones"]},
            "autocomplete_edge": {"type": "edge_ngram", "min_gram": 2, "max_gram": 15},
        },
        "analyzer": {
            # used at SEARCH time for the sayt field: lowercase only (do not split the typed text into ngrams)
            "sayt_search": {"type": "custom", "tokenizer": "standard", "filter": ["lowercase", "asciifolding"]},
            # used at INDEX time for the sayt field: "jacket" -> ja, jac, jack, jacke, jacket
            "sayt_index": {"type": "custom", "tokenizer": "standard", "filter": ["lowercase", "asciifolding", "autocomplete_edge"]},
            # english stemming + accent folding + our synonyms (search time only, so the index stays small)
            "name_english": {"type": "custom", "tokenizer": "standard", "filter": ["english_possessive", "lowercase", "asciifolding", "english_stop", "english_stem"]},
            "name_english_syn": {"type": "custom", "tokenizer": "standard", "filter": ["english_possessive", "lowercase", "asciifolding", "shop_synonyms", "english_stop", "english_stem"]},
        },
    },
}
# built-in filters we reference by name must be declared with their type:
SETTINGS["analysis"]["filter"]["english_stop"] = {"type": "stop", "stopwords": "_english_"}
SETTINGS["analysis"]["filter"]["english_stem"] = {"type": "stemmer", "language": "english"}
SETTINGS["analysis"]["filter"]["english_possessive"] = {"type": "stemmer", "language": "possessive_english"}

MAPPING = {
    "dynamic": "strict",        # unknown field = loud error instead of a silently wrong guess
    "properties": {
        "id": {"type": "keyword"},
        "name": {
            "type": "text",
            "analyzer": "name_english",
            "search_analyzer": "name_english_syn",
            "fields": {
                "keyword": {"type": "keyword"},
                "sayt": {"type": "text", "analyzer": "sayt_index", "search_analyzer": "sayt_search"},
            },
        },
        "brand": {"type": "text", "fields": {"keyword": {"type": "keyword"}}},
        "category": {"type": "keyword"},
        "description": {"type": "text", "analyzer": "english"},
        "priceMinor": {"type": "long"},
        "inStock": {"type": "boolean"},
        "ratingCount": {"type": "integer"},
        "createdAt": {"type": "date", "format": "yyyy-MM-dd"},
    },
}
