package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.json.JsonData;
import java.io.StringReader;
import java.util.Map;

/**
 * Lesson 13: the MISTAKES LAB. Break things on purpose, read the error, learn the fix, so it is not scary at work.
 *
 * Each block prints the real error text from your Elasticsearch.
 * Run:   mvn -q compile exec:java "-Dexec.mainClass=guide.Step13MistakesLab"
 */
public class Step13MistakesLab {
    public static void main(String[] args) throws Exception {
        Common.run(Step13MistakesLab::lesson);
    }

    static void lesson(ElasticsearchClient es) throws Exception {
        Loader.build(es, 20, false);
        String alias = Loader.ALIAS;
        String p0 = Common.loadProducts().get(0).toString();
        String base = p0.substring(0, p0.length() - 1);                       // the product JSON without its closing brace

        // 1. wrong type
        Common.expectError("1 wrong type", "send the right type, or fix the mapping with a new index",
                () -> es.index(i -> i.index(alias).id("x1").document(JsonData.fromJson(base + ",\"priceMinor\":\"cheap\"}"))));

        // 2. unknown field with dynamic: strict
        Common.expectError("2 strict mapping rejects an unknown field", "add the field to the mapping first (PUT _mapping), then send it",
                () -> es.index(i -> i.index(alias).id("x2").document(JsonData.fromJson(base + ",\"colour\":\"red\"}"))));

        // 3. index already exists
        Common.expectError("3 resource_already_exists", "check exists() first, or delete the old index, or use a new name",
                () -> Loader.createIndex(es, Loader.INDEX_V1));

        // 4. version conflict
        var d = es.get(g -> g.index(alias).id("p010"), JsonData.class);
        es.update(u -> u.index(alias).id("p010").doc(Map.of("priceMinor", 50000)), JsonData.class);
        Common.expectError("4 version_conflict", "re-read the document (new seq_no) and retry the update",
                () -> es.update(u -> u.index(alias).id("p010").doc(Map.of("priceMinor", 40000)).ifSeqNo(d.seqNo()).ifPrimaryTerm(d.primaryTerm()), JsonData.class));

        // 5. sort / aggregate on an analyzed text field
        Common.expectError("5 sort on a text field", "sort/aggregate on the .keyword subfield (name.keyword) or a keyword field",
                () -> Common.search(es, alias, "{\"sort\":[{\"name\":\"asc\"}]}"));
        Common.expectError("5b aggregate on a text field", "use brand.keyword",
                () -> Common.search(es, alias, "{\"size\":0,\"aggs\":{\"b\":{\"terms\":{\"field\":\"brand\"}}}}"));

        // 6. results window
        Common.expectError("6 max_result_window", "use search_after (or the PIT API) for deep paging, not a bigger window",
                () -> Common.search(es, alias, "{\"from\":10000,\"size\":10}"));

        // 7. missing index
        Common.expectError("7 index_not_found", "check the name, the alias, and that the load step ran",
                () -> Common.search(es, Common.guard("guide_no_such_index"), "{}"));

        // 8. bad query JSON
        Common.expectError("8 unknown query type", "check the spelling; the error names the clause",
                () -> Common.search(es, alias, "{\"query\":{\"matchh\":{\"name\":\"x\"}}}"));

        // 9. yellow status
        System.out.println("\n[9 yellow cluster] Create an index with number_of_replicas=1 on a ONE-node cluster:");
        String tmp = Common.guard("guide_yellow_demo");
        if (es.indices().exists(e -> e.index(tmp)).value()) {
            es.indices().delete(x -> x.index(tmp));
        }
        es.indices().create(c -> c.index(tmp).settings(s -> s.numberOfShards("1").numberOfReplicas("1")));
        es.cluster().health(h -> h.index(tmp).waitForStatus(co.elastic.clients.elasticsearch._types.HealthStatus.Yellow).timeout(t -> t.time("30s")));
        System.out.println("  health: " + es.cluster().health(h -> h.index(tmp)).status() + " (the replica has no 2nd node to live on)");
        es.cat().shards(s -> s.index(tmp)).shards().forEach(r ->
                System.out.println("  " + r.index() + " shard " + r.shard() + " " + (r.prirep().equals("p") ? "primary" : "replica") + " " + r.state()));
        es.indices().putSettings(p -> p.index(tmp).withJson(new StringReader("{\"index\":{\"number_of_replicas\":0}}")));
        es.cluster().health(h -> h.index(tmp).waitForStatus(co.elastic.clients.elasticsearch._types.HealthStatus.Green).timeout(t -> t.time("30s")));
        System.out.println("  FIX    : set replicas to 0 on a single-node dev machine -> " + es.cluster().health(h -> h.index(tmp)).status());
        es.indices().delete(x -> x.index(tmp));
    }
}
