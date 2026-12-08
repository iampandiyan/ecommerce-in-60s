"""Lesson 4 (Search Admin): analyzers = how text becomes tokens.

analyzer = char_filters (clean raw text)  ->  ONE tokenizer (cut into pieces)  ->  token filters (change each piece)
Search finds documents whose TOKENS equal the query's tokens, so the analyzer decides what matches.
REST:  POST /_analyze {"analyzer":"english","text":"..."}      (needs no index at all)
Run:  python 04_analyzers.py
"""
from common import client, guard, show
from schema import MAPPING, SETTINGS

es = client()


def tokens(text, **kw):
    resp = es.indices.analyze(text=text, **kw)
    return [t["token"] for t in resp["tokens"]]


def row(label, text, **kw):
    print(f"  {label:<34} {tokens(text, **kw)}")


SENTENCE = "Men's Waterproof Rain-Jackets, 20% OFF!"
print(f'\n=== Built-in analyzers on:  "{SENTENCE}"')
for a in ("standard", "simple", "whitespace", "keyword", "stop", "english"):
    row(a, SENTENCE, analyzer=a)
print("""
standard    the default: splits on word boundaries, lowercases, drops punctuation
simple      splits at anything that is not a letter (the digits 20 vanish!), lowercases
whitespace  splits only on spaces, keeps case and punctuation
keyword     does nothing: the whole text is ONE token (for ids, exact values)
stop        like simple, then removes common words (the, a, of ...)
english     standard + possessive removal + stop words + stemming (jackets -> jacket)""")

print("\n=== Tokenizers alone (no filters)")
row("standard", "Rain-Jacket (blue)", tokenizer="standard")
row("whitespace", "Rain-Jacket (blue)", tokenizer="whitespace")
row("keyword", "Rain-Jacket (blue)", tokenizer="keyword")
row("pattern split on -", "red-blue-green", tokenizer={"type": "pattern", "pattern": "-"})
row("ngram 2..3", "jack", tokenizer={"type": "ngram", "min_gram": 2, "max_gram": 3})
row("edge_ngram 2..5", "jacket", tokenizer={"type": "edge_ngram", "min_gram": 2, "max_gram": 5, "token_chars": ["letter"]})

print("\n=== Token filters (tokenizer standard + one filter)")
row("lowercase", "Rain JACKET", tokenizer="standard", filter=["lowercase"])
row("asciifolding (Café -> Cafe)", "Café crème", tokenizer="standard", filter=["lowercase", "asciifolding"])
row("stop", "the jacket of the rain", tokenizer="standard", filter=["lowercase", "stop"])
row("stemmer (english)", "running jackets", tokenizer="standard", filter=["lowercase", {"type": "stemmer", "language": "english"}])
row("synonym raincoat=poncho", "poncho", tokenizer="standard", filter=[{"type": "synonym", "synonyms": ["raincoat, poncho"]}])
row("html_strip char_filter", "<b>Rain</b> coat", tokenizer="standard", char_filter=["html_strip"])

# --- Use our finished index analyzers (schema.py) --------------------------------------------------------------
NAME = guard("guide_analyzer_demo")
if es.indices.exists(index=NAME):
    es.indices.delete(index=NAME)
es.indices.create(index=NAME, settings=SETTINGS, mappings=MAPPING)

print('\n=== Same text through the fields of OUR mapping (analyze with field=...)')
for text in ("Men's Waterproof Rain-Jacket, 20% OFF!", "Café Wireless Earphones"):
    print(f'\n  "{text}"')
    for field in ("name", "name.keyword", "name.sayt"):
        resp = es.indices.analyze(index=NAME, field=field, text=text)
        print(f"    stored in {field:<13} -> {[t['token'] for t in resp['tokens']]}")
    resp = es.indices.analyze(index=NAME, analyzer="name_english_syn", text="poncho")
    print(f"    search-time 'poncho' (synonyms)   -> {[t['token'] for t in resp['tokens']]}")

print("\nUse-case table:")
print("""  exact id / sku / category ........ keyword
  product names and descriptions ... english (stemming) or standard
  accents (Café) ................... asciifolding filter
  autocomplete as you type ......... edge_ngram at INDEX time, plain analyzer at SEARCH time
  'raincoat' = 'poncho' ............ synonym filter
  other languages .................. the matching language analyzer (hindi, french ...)""")
es.indices.delete(index=NAME)
