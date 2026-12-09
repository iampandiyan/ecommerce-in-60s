"""Tests. The embedder tests need nothing. The search tests need a running Elasticsearch and are skipped without one.
Run:  python -m pytest -q
"""
import math

import pytest

from common import client, guard, load_products
from toy_embedder import ToyEmbedder, compose_text

model = ToyEmbedder(dims=64)


def cos(a, b):
    return sum(x * y for x, y in zip(a, b))          # vectors are unit length


def test_vector_has_the_right_size_and_unit_length():
    v = model.embed(["running shoes"])[0]
    assert len(v) == 64 and math.isclose(sum(x * x for x in v), 1.0, rel_tol=1e-9)


def test_same_text_gives_the_same_vector():
    assert model.embed(["running shoes"]) == model.embed(["running shoes"])


def test_similar_meaning_is_closer_than_unrelated():
    jog, run, lamp = model.embed(["jogging sneakers", "running shoes", "led desk lamp"])
    assert cos(jog, run) > cos(jog, lamp)


def test_empty_text_does_not_crash():
    assert len(model.embed([""])[0]) == 64


def test_guard_refuses_other_indexes():
    assert guard("demo_x") == "demo_x"
    with pytest.raises(ValueError):
        guard("products")


def test_sample_data_has_the_words_the_demo_relies_on():
    text = " ".join(compose_text(p) for p in load_products()).lower()
    assert "jogging" not in text and "sneaker" not in text      # so keywords find nothing for "jogging sneakers"
    assert "running shoes" in text


@pytest.fixture(scope="module")
def es():
    c = client()
    try:
        c.info()
    except Exception:
        pytest.skip("Elasticsearch is not running")
    import semantic_demo
    semantic_demo.build_index(c)
    yield c
    c.indices.delete(index=semantic_demo.INDEX, ignore_unavailable=True)


def test_keywords_find_nothing_but_meaning_finds_running_shoes(es):
    import semantic_demo as d
    assert d.search(es, query=d.keyword_clause("jogging sneakers")) == []
    names = [n for _, _, n in d.search(es, knn=d.knn_clause("jogging sneakers", d.MIN_SIMILARITY))]
    assert "Cushioned Running Shoes" in names
    hybrid = [n for _, _, n in d.search(es, query=d.keyword_clause("jogging sneakers"),
                                        knn=d.knn_clause("jogging sneakers", d.MIN_SIMILARITY, d.VECTOR_WEIGHT))]
    assert "Cushioned Running Shoes" in hybrid


def test_exact_model_number_is_first_in_hybrid(es):
    import semantic_demo as d
    rows = d.search(es, query=d.keyword_clause("QC-45"), knn=d.knn_clause("QC-45", d.MIN_SIMILARITY, d.VECTOR_WEIGHT))
    assert rows[0][2] == "Studio Headphones QC-45"


def test_cut_off_silences_nonsense_but_only_when_set_for_this_toy(es):
    import semantic_demo as d
    assert d.search(es, knn=d.knn_clause("zzqxv", d.MIN_SIMILARITY)) == []
    assert len(d.search(es, knn=d.knn_clause("zzqxv", None))) == d.K          # no cut-off: the nearest five come back anyway
    assert len(d.search(es, knn=d.knn_clause("zzqxv", 0.4))) >= 1             # a cut-off set too low lets weak matches through
