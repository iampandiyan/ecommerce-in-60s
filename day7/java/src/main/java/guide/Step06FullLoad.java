package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import co.elastic.clients.elasticsearch.core.bulk.BulkResponseItem;
import co.elastic.clients.json.JsonData;
import jakarta.json.Json;
import jakarta.json.JsonObject;
import java.util.List;

/**
 * Lesson 6 (Catalog Engineer): FULL LOAD = put every product into the index, using the bulk API.
 *
 * One HTTP call per document is slow. _bulk sends many in one request. The reply says, per item, whether it worked,
 * so one bad document does not stop the rest (and you MUST read the reply, the HTTP status is still 200).
 * REST:  POST /_bulk   (newline-separated JSON: action line, document line, ...)     POST /idx/_refresh     GET /idx/_count
 * Run:   mvn -q compile exec:java "-Dexec.mainClass=guide.Step06FullLoad"
 */
public class Step06FullLoad {
    public static void main(String[] args) throws Exception {
        Common.run(Step06FullLoad::lesson);
    }

    static void lesson(ElasticsearchClient es) throws Exception {
        System.out.println("Loading 60 products in batches of 20 ...");
        int[] result = Loader.build(es, 20, true);
        Common.show("Result", "indexed=" + result[0] + " errors=" + result[1]);
        System.out.println("count via alias: " + es.count(c -> c.index(Loader.ALIAS)).count() + " (should be 60)");

        // --- refresh: why a fresh document may be invisible for a moment ---------------------------------------
        System.out.println("\n--- near-real-time search");
        JsonObject first = Common.loadProducts().get(0);
        JsonObject fresh = Json.createObjectBuilder(first).add("id", "p901").add("name", "Brand New Jacket").build();
        es.index(i -> i.index(Loader.INDEX_V1).id("p901").document(Common.doc(fresh)));           // no refresh yet
        long before = Common.count(es, Loader.ALIAS, "{\"match\":{\"name\":\"brand\"}}");
        es.indices().refresh(r -> r.index(Loader.INDEX_V1));                                       // now it becomes searchable
        long after = Common.count(es, Loader.ALIAS, "{\"match\":{\"name\":\"brand\"}}");
        System.out.println("search for 'brand' before refresh: " + before + "   after refresh: " + after);
        System.out.println("By default Elasticsearch refreshes about every 1 second on its own. In bulk loads, do not refresh per batch: refresh ONCE at the end.");
        es.delete(d -> d.index(Loader.INDEX_V1).id("p901").refresh(co.elastic.clients.elasticsearch._types.Refresh.True));

        // --- partial failure: one bad document among good ones --------------------------------------------------
        System.out.println("\n--- one bad document in a bulk request");
        JsonObject second = Common.loadProducts().get(1);
        JsonObject good = Json.createObjectBuilder(second).add("id", "p902").add("name", "Good Item").build();
        JsonObject bad = Json.createObjectBuilder(second).add("id", "p903").add("name", "Bad Item").add("priceMinor", "free").build();   // wrong type
        BulkResponse resp = Loader.bulkIndex(es, Loader.INDEX_V1, List.of(good, bad), true);
        System.out.println("bulk 'errors' flag: " + resp.errors());
        for (BulkResponseItem item : resp.items()) {
            System.out.println("  " + item.id() + ": HTTP " + item.status() + " " + (item.error() == null ? "ok" : item.error().type()));
        }
        System.out.println("Rule: always check resp.errors(); retry or log only the failed items.");
        es.delete(d -> d.index(Loader.INDEX_V1).id("p902").refresh(co.elastic.clients.elasticsearch._types.Refresh.True));
        System.out.println("count now: " + es.count(c -> c.index(Loader.ALIAS)).count());
    }
}
