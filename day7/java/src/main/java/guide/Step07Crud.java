package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.core.GetResponse;
import co.elastic.clients.json.JsonData;

/**
 * Lesson 7 (Catalog Engineer): one document at a time: create, read, replace, delete.
 *
 * _id is the document's identity. Using YOUR id (the product id) makes writes repeatable: the same write twice = one document.
 * REST:  PUT /idx/_create/ID    PUT /idx/_doc/ID    GET /idx/_doc/ID    DELETE /idx/_doc/ID
 * Run:   mvn -q compile exec:java "-Dexec.mainClass=guide.Step07Crud"
 */
public class Step07Crud {
    public static void main(String[] args) throws Exception {
        Common.run(Step07Crud::lesson);
    }

    static String product(long priceMinor) {
        return "{\"id\":\"p950\",\"name\":\"Sample Trekking Pole\",\"brand\":\"Summit\",\"category\":\"fitness\","
                + "\"description\":\"Light folding pole for hikes.\",\"priceMinor\":" + priceMinor
                + ",\"inStock\":true,\"ratingCount\":0,\"createdAt\":\"2026-11-04\"}";
    }

    static void lesson(ElasticsearchClient es) throws Exception {
        Loader.ensure(es);
        String alias = Loader.ALIAS;
        if (es.exists(e -> e.index(alias).id("p950")).value()) {                      // start clean if a previous run left it behind
            es.delete(d -> d.index(alias).id("p950").refresh(Refresh.True));
        }

        var created = es.create(c -> c.index(alias).id("p950").document(JsonData.fromJson(product(129900))));   // CREATE: fails if the id exists
        Common.show("create", "result=" + created.result() + " version=" + created.version());
        Common.expectError("create again", "use index() to replace, or update() to change fields",
                () -> es.create(c -> c.index(alias).id("p950").document(JsonData.fromJson(product(129900)))));

        var replaced = es.index(i -> i.index(alias).id("p950").document(JsonData.fromJson(product(119900))));   // INDEX: create or REPLACE
        Common.show("index (replace)", "result=" + replaced.result() + " version=" + replaced.version() + " seq_no=" + replaced.seqNo());

        GetResponse<JsonData> got = es.get(g -> g.index(alias).id("p950"), JsonData.class);
        Common.show("get", got.source().toJson().asJsonObject().getJsonNumber("priceMinor"));
        GetResponse<JsonData> some = es.get(g -> g.index(alias).id("p950").sourceIncludes("name", "priceMinor"), JsonData.class);
        Common.show("get only some fields", some.source());
        System.out.println("exists? " + es.exists(e -> e.index(alias).id("p950")).value());

        es.delete(d -> d.index(alias).id("p950").refresh(Refresh.True));
        GetResponse<JsonData> gone = es.get(g -> g.index(alias).id("p950"), JsonData.class);
        System.out.println("after delete: found=" + gone.found() + "  (the REST call answers 404; the Java client returns found=false)");
        System.out.println("\nNote: index() REPLACES the whole document. To change one field safely use update (lesson 8).");
    }
}
