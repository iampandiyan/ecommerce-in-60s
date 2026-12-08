package guide;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.ElasticsearchException;
import co.elastic.clients.elasticsearch._types.VersionType;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import co.elastic.clients.json.JsonData;
import jakarta.json.Json;
import jakarta.json.JsonObject;
import java.io.StringReader;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;

/**
 * Tests for the guide's code. They run against YOUR Elasticsearch (ES_URL) and only touch indexes named guide_*.
 * Skipped automatically when Elasticsearch is not reachable.   Run:  mvn test
 */
class GuideTest {
    static ElasticsearchClient es;

    @BeforeAll
    static void connect() throws Exception {
        es = Common.client();
        boolean up;
        try {
            es.info();
            up = true;
        } catch (Exception e) {
            up = false;
        }
        assumeTrue(up, "no Elasticsearch at " + Common.ES_URL);
        Loader.build(es, 20, false);
    }

    @AfterAll
    static void close() throws Exception {
        if (es != null) {
            es._transport().close();
        }
    }

    // ---- no server needed -------------------------------------------------------------------------------------

    @Test
    void guardRefusesOtherIndexNames() {
        assertThatThrownBy(() -> Common.guard("products")).isInstanceOf(IllegalArgumentException.class);
        assertThat(Common.guard("guide_ok")).isEqualTo("guide_ok");
    }

    @Test
    void sampleDataHasSixtyProductsAndMoneyIsWholePaise() {
        List<JsonObject> docs = Common.loadProducts();
        assertThat(docs).hasSize(60);
        assertThat(docs.get(0).containsKey("inStock") && docs.get(0).containsKey("ratingCount") && docs.get(0).containsKey("createdAt")).isTrue();
        assertThat(docs).allSatisfy(d -> assertThat(d.get("priceMinor").getValueType()).isEqualTo(jakarta.json.JsonValue.ValueType.NUMBER));
    }

    @Test
    void toyEmbedderIsDeterministicAndUnitLength() {
        var a = ToyEmbedder.embed("rain coat");
        assertThat(a).hasSize(ToyEmbedder.DIMS).isEqualTo(ToyEmbedder.embed("rain coat"));
        double norm = a.stream().mapToDouble(x -> x * x).sum();
        assertThat(norm).isBetween(0.999, 1.001);
    }

    // ---- against Elasticsearch ---------------------------------------------------------------------------------

    @Test
    void englishAnalyzerStemsAndDropsPossessive() throws Exception {
        assertThat(Common.analyze(es, null, "{\"analyzer\":\"english\",\"text\":\"Men's Jackets\"}")).containsExactly("men", "jacket");
    }

    @Test
    void fullLoadIndexesAllSixtyThroughTheAlias() throws Exception {
        assertThat(es.count(c -> c.index(Loader.ALIAS)).count()).isEqualTo(60);
    }

    @Test
    void strictMappingRejectsUnknownField() {
        String base = Common.loadProducts().get(0).toString();
        String bad = base.substring(0, base.length() - 1) + ",\"colour\":\"red\"}";
        assertThatThrownBy(() -> es.index(i -> i.index(Loader.ALIAS).id("t1").document(JsonData.fromJson(bad))))
                .isInstanceOfSatisfying(ElasticsearchException.class, e -> assertThat(e.error().type()).isEqualTo("strict_dynamic_mapping_exception"));
    }

    @Test
    void bulkReportsPartialFailurePerItem() throws Exception {
        JsonObject p = Common.loadProducts().get(0);
        JsonObject good = Json.createObjectBuilder(p).add("id", "t2").build();
        JsonObject bad = Json.createObjectBuilder(p).add("id", "t3").add("priceMinor", "free").build();
        BulkResponse r = Loader.bulkIndex(es, Loader.INDEX_V1, List.of(good, bad), true);
        assertThat(r.errors()).isTrue();
        assertThat(r.items().get(0).status()).isEqualTo(201);
        assertThat(r.items().get(1).status()).isEqualTo(400);
        es.delete(d -> d.index(Loader.INDEX_V1).id("t2").refresh(co.elastic.clients.elasticsearch._types.Refresh.True));
    }

    @Test
    void termOnKeywordIsCaseSensitiveButMatchOnTextIsNot() throws Exception {
        assertThat(Common.count(es, Loader.ALIAS, "{\"term\":{\"category\":\"audio\"}}")).isEqualTo(8);
        assertThat(Common.count(es, Loader.ALIAS, "{\"term\":{\"category\":\"Audio\"}}")).isZero();
        assertThat(Common.count(es, Loader.ALIAS, "{\"match\":{\"name\":\"HEADPHONES\"}}")).isGreaterThanOrEqualTo(1);
    }

    @Test
    void partialUpdateChangesOnlySentFields() throws Exception {
        var before = es.get(g -> g.index(Loader.ALIAS).id("p001"), JsonData.class).source().toJson().asJsonObject();
        es.update(u -> u.index(Loader.ALIAS).id("p001").doc(Map.of("priceMinor", 1)), JsonData.class);
        var after = es.get(g -> g.index(Loader.ALIAS).id("p001"), JsonData.class).source().toJson().asJsonObject();
        assertThat(after.getInt("priceMinor")).isEqualTo(1);
        assertThat(after.getString("name")).isEqualTo(before.getString("name"));
        assertThat(after.getString("brand")).isEqualTo(before.getString("brand"));
    }

    @Test
    void updateOfMissingDocumentIs404() {
        assertThatThrownBy(() -> es.update(u -> u.index(Loader.ALIAS).id("nope").doc(Map.of("priceMinor", 1)), JsonData.class))
                .isInstanceOfSatisfying(ElasticsearchException.class, e -> assertThat(e.status()).isEqualTo(404));
    }

    @Test
    void staleConcurrentUpdateIsRejected() throws Exception {
        var d = es.get(g -> g.index(Loader.ALIAS).id("p003"), JsonData.class);
        es.update(u -> u.index(Loader.ALIAS).id("p003").doc(Map.of("priceMinor", 5)).ifSeqNo(d.seqNo()).ifPrimaryTerm(d.primaryTerm()), JsonData.class);
        assertThatThrownBy(() -> es.update(u -> u.index(Loader.ALIAS).id("p003").doc(Map.of("priceMinor", 6)).ifSeqNo(d.seqNo()).ifPrimaryTerm(d.primaryTerm()), JsonData.class))
                .isInstanceOfSatisfying(ElasticsearchException.class, e -> assertThat(e.status()).isEqualTo(409));
    }

    @Test
    void olderExternalVersionNeverOverwritesNewer() throws Exception {
        JsonData src = es.get(g -> g.index(Loader.ALIAS).id("p005"), JsonData.class).source();
        es.index(i -> i.index(Loader.ALIAS).id("p005").version(50L).versionType(VersionType.External).document(src));
        assertThatThrownBy(() -> es.index(i -> i.index(Loader.ALIAS).id("p005").version(40L).versionType(VersionType.External).document(src)))
                .isInstanceOfSatisfying(ElasticsearchException.class, e -> assertThat(e.status()).isEqualTo(409));
    }

    @Test
    void fuzzinessFindsTypoAndPlainMatchDoesNot() throws Exception {
        assertThat(Common.count(es, Loader.ALIAS, "{\"match\":{\"name\":\"jaket\"}}")).isZero();
        assertThat(Common.count(es, Loader.ALIAS, "{\"match\":{\"name\":{\"query\":\"jaket\",\"fuzziness\":\"AUTO\"}}}")).isGreaterThanOrEqualTo(1);
    }

    @Test
    void autocompleteUsesEdgeNgrams() throws Exception {
        var r = Common.search(es, Loader.ALIAS, "{\"_source\":[\"name\"],\"query\":{\"match\":{\"name.sayt\":\"waterp\"}}}");
        assertThat(r.hits().hits()).isNotEmpty().allSatisfy(h -> assertThat(Common.source(h).getString("name").toLowerCase()).contains("waterproof"));
    }

    @Test
    void phraseRequiresOrder() throws Exception {
        String ok = "{\"match_phrase\":{\"name\":{\"query\":\"rain coat\",\"analyzer\":\"name_english\"}}}";
        String wrong = "{\"match_phrase\":{\"name\":{\"query\":\"coat rain\",\"analyzer\":\"name_english\"}}}";
        assertThat(Common.count(es, Loader.ALIAS, ok)).isEqualTo(1);
        assertThat(Common.count(es, Loader.ALIAS, wrong)).isZero();
    }

    @Test
    void sortOnTextFieldIsRefusedButKeywordWorks() throws Exception {
        assertThatThrownBy(() -> Common.search(es, Loader.ALIAS, "{\"sort\":[{\"name\":\"asc\"}]}")).isInstanceOf(ElasticsearchException.class);
        assertThat(Common.search(es, Loader.ALIAS, "{\"size\":1,\"sort\":[{\"name.keyword\":\"asc\"}]}").hits().hits()).hasSize(1);
    }

    @Test
    void deepPagingBeyondTheWindowIsRefused() {
        assertThatThrownBy(() -> Common.search(es, Loader.ALIAS, "{\"from\":10000,\"size\":10}")).isInstanceOf(ElasticsearchException.class);
    }

    @Test
    void postFilterNarrowsHitsButNotTheFacet() throws Exception {
        var r = es.search(s -> s.index(Loader.ALIAS).withJson(new StringReader(
                "{\"size\":0,\"post_filter\":{\"term\":{\"category\":\"outerwear\"}},\"aggs\":{\"c\":{\"terms\":{\"field\":\"category\"}}}}")), Void.class);
        assertThat(r.hits().total().value()).isEqualTo(9);
        assertThat(r.aggregations().get("c").sterms().buckets().array()).hasSize(8);
    }

    @Test
    void aliasSwapIsAtomicAndRollbackWorks() throws Exception {
        String v2 = Common.guard("guide_test_v2");
        if (es.indices().exists(e -> e.index(v2)).value()) {
            es.indices().delete(d -> d.index(v2));
        }
        Loader.createIndex(es, v2);
        Step05Aliases.swap(es, Loader.ALIAS, Loader.INDEX_V1, v2);
        assertThat(Step05Aliases.pointsTo(es, Loader.ALIAS)).containsExactly(v2);
        assertThat(es.count(c -> c.index(Loader.ALIAS)).count()).isZero();
        Step05Aliases.swap(es, Loader.ALIAS, v2, Loader.INDEX_V1);
        assertThat(es.count(c -> c.index(Loader.ALIAS)).count()).isEqualTo(60);
        es.indices().delete(d -> d.index(v2));
    }
}
