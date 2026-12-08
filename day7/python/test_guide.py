"""Tests for the guide's code. They run against YOUR Elasticsearch (ES_URL) and only touch indexes named guide_*.
Skipped automatically when Elasticsearch is not reachable.   Run:  python -m pytest -q
"""
import pytest
from elasticsearch import BadRequestError, ConflictError, NotFoundError

import common
import loader
from schema import MAPPING, SETTINGS

es = common.client()
try:
    es.info()
    UP = True
except Exception:  # noqa: BLE001 (any connection problem means "no server")
    UP = False

needs_es = pytest.mark.skipif(not UP, reason=f"no Elasticsearch at {common.ES_URL}")


@pytest.fixture(scope="module")
def products():
    loader.build(es, verbose=False)
    return loader.ALIAS


def test_guard_refuses_other_index_names():
    with pytest.raises(ValueError):
        common.guard("products")
    assert common.guard("guide_ok") == "guide_ok"


def test_sample_data_has_sixty_products_with_demo_fields():
    docs = common.load_products()
    assert len(docs) == 60 and {"inStock", "ratingCount", "createdAt"} <= set(docs[0])
    assert all(isinstance(d["priceMinor"], int) for d in docs)          # money is whole paise


@needs_es
def test_english_analyzer_stems_and_drops_possessive():
    tokens = [t["token"] for t in es.indices.analyze(analyzer="english", text="Men's Jackets")["tokens"]]
    assert tokens == ["men", "jacket"]


@needs_es
def test_full_load_indexes_all_sixty_and_alias_works(products):
    assert es.count(index=products)["count"] == 60


@needs_es
def test_strict_mapping_rejects_unknown_field(products):
    doc = {**common.load_products()[0], "id": "t1", "colour": "red"}
    with pytest.raises(BadRequestError) as e:
        es.index(index=products, id="t1", document=doc)
    assert e.value.info["error"]["type"] == "strict_dynamic_mapping_exception"


@needs_es
def test_bulk_reports_partial_failure_per_item(products):
    good = {**common.load_products()[0], "id": "t2"}
    bad = {**common.load_products()[0], "id": "t3", "priceMinor": "free"}
    resp = es.bulk(operations=list(loader.bulk_actions(loader.INDEX_V1, [good, bad])), refresh=True)
    assert resp["errors"] is True
    statuses = {i["index"]["_id"]: i["index"]["status"] for i in resp["items"]}
    assert statuses == {"t2": 201, "t3": 400}
    es.delete(index=loader.INDEX_V1, id="t2", refresh=True)


@needs_es
def test_term_on_keyword_is_case_sensitive_but_match_on_text_is_not(products):
    assert es.count(index=products, query={"term": {"category": "audio"}})["count"] == 8
    assert es.count(index=products, query={"term": {"category": "Audio"}})["count"] == 0
    assert es.count(index=products, query={"match": {"name": "HEADPHONES"}})["count"] >= 1


@needs_es
def test_partial_update_changes_only_sent_fields(products):
    before = es.get(index=products, id="p001")["_source"]
    es.update(index=products, id="p001", doc={"priceMinor": 1})
    after = es.get(index=products, id="p001")["_source"]
    assert after["priceMinor"] == 1 and after["name"] == before["name"] and after["brand"] == before["brand"]


@needs_es
def test_update_of_missing_document_is_404_and_upsert_creates(products):
    with pytest.raises(NotFoundError):
        es.update(index=products, id="nope", doc={"priceMinor": 1})
    r = es.update(index=products, id="t4", doc=common.load_products()[0] | {"id": "t4"}, doc_as_upsert=True)
    assert r["result"] == "created"
    es.delete(index=products, id="t4", refresh=True)


@needs_es
def test_stale_concurrent_update_is_rejected(products):
    d = es.get(index=products, id="p003")
    es.update(index=products, id="p003", doc={"priceMinor": 5}, if_seq_no=d["_seq_no"], if_primary_term=d["_primary_term"])
    with pytest.raises(ConflictError):
        es.update(index=products, id="p003", doc={"priceMinor": 6}, if_seq_no=d["_seq_no"], if_primary_term=d["_primary_term"])


@needs_es
def test_older_external_version_never_overwrites_newer(products):
    src = es.get(index=products, id="p005")["_source"]
    es.index(index=products, id="p005", version=50, version_type="external", document={**src, "priceMinor": 111})
    with pytest.raises(ConflictError):
        es.index(index=products, id="p005", version=40, version_type="external", document={**src, "priceMinor": 222})
    assert es.get(index=products, id="p005")["_source"]["priceMinor"] == 111


@needs_es
def test_fuzziness_finds_typo_and_plain_match_does_not(products):
    assert es.count(index=products, query={"match": {"name": "jaket"}})["count"] == 0
    assert es.count(index=products, query={"match": {"name": {"query": "jaket", "fuzziness": "AUTO"}}})["count"] >= 1


@needs_es
def test_autocomplete_uses_edge_ngrams(products):
    hits = es.search(index=products, query={"match": {"name.sayt": "waterp"}}, source=["name"])["hits"]["hits"]
    assert hits and all("waterproof" in h["_source"]["name"].lower() for h in hits)


@needs_es
def test_phrase_requires_order(products):
    q = lambda text: {"match_phrase": {"name": {"query": text, "analyzer": "name_english"}}}  # noqa: E731
    assert es.count(index=products, query=q("rain coat"))["count"] == 1
    assert es.count(index=products, query=q("coat rain"))["count"] == 0


@needs_es
def test_sort_on_text_field_is_refused_but_keyword_works(products):
    with pytest.raises(BadRequestError):
        es.search(index=products, sort=[{"name": "asc"}])
    assert es.search(index=products, sort=[{"name.keyword": "asc"}], size=1)["hits"]["hits"]


@needs_es
def test_deep_paging_beyond_window_is_refused(products):
    with pytest.raises(BadRequestError):
        es.search(index=products, from_=10000, size=10)


@needs_es
def test_post_filter_narrows_hits_but_not_facet(products):
    r = es.search(index=products, size=0, post_filter={"term": {"category": "outerwear"}}, aggs={"c": {"terms": {"field": "category"}}})
    assert r["hits"]["total"]["value"] == 9 and len(r["aggregations"]["c"]["buckets"]) == 8


@needs_es
def test_alias_swap_is_atomic_and_rollback_works():
    v2 = common.guard("guide_test_v2")
    if es.indices.exists(index=v2):
        es.indices.delete(index=v2)
    loader.build(es, verbose=False)
    es.indices.create(index=v2, settings=SETTINGS, mappings=MAPPING)
    es.indices.update_aliases(actions=[{"remove": {"index": loader.INDEX_V1, "alias": loader.ALIAS}}, {"add": {"index": v2, "alias": loader.ALIAS}}])
    assert list(es.indices.get_alias(name=loader.ALIAS)) == [v2] and es.count(index=loader.ALIAS)["count"] == 0
    es.indices.update_aliases(actions=[{"remove": {"index": v2, "alias": loader.ALIAS}}, {"add": {"index": loader.INDEX_V1, "alias": loader.ALIAS}}])
    assert es.count(index=loader.ALIAS)["count"] == 60
    es.indices.delete(index=v2)
