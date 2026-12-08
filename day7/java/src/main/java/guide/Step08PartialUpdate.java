package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch._types.VersionType;
import co.elastic.clients.elasticsearch.core.GetResponse;
import co.elastic.clients.json.JsonData;
import jakarta.json.Json;
import jakarta.json.JsonArray;
import jakarta.json.JsonObject;
import jakarta.json.JsonObjectBuilder;
import java.io.StringReader;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * Lesson 8 (Catalog Engineer): PARTIAL UPDATE = change a few fields without sending the whole document.
 *
 * Why it matters: a price change is a tiny edit. You do not re-send (or re-embed) the whole product.
 * Inside, Elasticsearch still rewrites the document (Lucene segments are immutable), but YOU send only the change.
 * REST:  POST /idx/_update/ID {"doc":{...}}   {"script":{...}}   {"doc":{...},"doc_as_upsert":true}   POST /idx/_update_by_query
 * Run:   mvn -q compile exec:java "-Dexec.mainClass=guide.Step08PartialUpdate"
 */
public class Step08PartialUpdate {
    public static void main(String[] args) throws Exception {
        Common.run(Step08PartialUpdate::lesson);
    }

    static String fields(ElasticsearchClient es, String id) throws Exception {
        GetResponse<JsonData> r = es.get(g -> g.index(Loader.ALIAS).id(id).sourceIncludes("priceMinor", "inStock", "ratingCount"), JsonData.class);
        return r.source().toJson().toString();
    }

    static void lesson(ElasticsearchClient es) throws Exception {
        Loader.build(es, 20, false);                                          // fresh, known starting point
        String alias = Loader.ALIAS;

        // 1) partial doc update
        System.out.println("before: " + fields(es, "p001"));
        es.update(u -> u.index(alias).id("p001").refresh(Refresh.True).doc(Map.of("priceMinor", 199900)), JsonData.class);
        System.out.println("after : " + fields(es, "p001") + "   <- name, brand, description untouched");

        // 2) scripted update (Painless): compute the new value on the server, no read-modify-write race
        es.update(u -> u.index(alias).id("p001").refresh(Refresh.True)
                .script(s -> s.source(src -> src.scriptString("ctx._source.ratingCount += params.n")).lang("painless").params("n", JsonData.of(5))), JsonData.class);
        System.out.println("script +5 ratingCount: " + fields(es, "p001"));

        // 3) upsert: update if it exists, create if it does not
        Map<String, Object> newDoc = Map.of("id", "p777", "name", "Upserted Item", "brand", "Test", "category", "home", "description", "x",
                "priceMinor", 100, "inStock", true, "ratingCount", 0, "createdAt", "2026-11-04");
        System.out.println("upsert new id -> " + es.update(u -> u.index(alias).id("p777").doc(newDoc).docAsUpsert(true), JsonData.class).result());
        System.out.println("upsert again  -> " + es.update(u -> u.index(alias).id("p777").doc(Map.of("priceMinor", 150)).docAsUpsert(true), JsonData.class).result());
        es.delete(d -> d.index(alias).id("p777").refresh(Refresh.True));

        // 4) update a missing document without upsert is an error (the catalogue owns creating documents)
        Common.expectError("update of a missing id", "never creates: send the document through the catalogue first",
                () -> es.update(u -> u.index(alias).id("p999").doc(Map.of("priceMinor", 1)), JsonData.class));

        // 5) many partial updates in ONE bulk request, from a file of changes
        JsonArray changes = Common.parse("{\"c\":" + Common.resource("products_v2_changes.json") + "}").getJsonArray("c");
        List<co.elastic.clients.elasticsearch.core.bulk.BulkOperation> ops = new ArrayList<>();
        for (int i = 0; i < changes.size(); i++) {
            JsonObject c = changes.getJsonObject(i);
            JsonObjectBuilder partial = Json.createObjectBuilder(c);
            partial.remove("id");
            partial.remove("note");
            String id = c.getString("id");
            JsonData partialDoc = JsonData.fromJson(partial.build().toString());
            ops.add(co.elastic.clients.elasticsearch.core.bulk.BulkOperation.of(o -> o.update(up -> up.index(Loader.INDEX_V1).id(id).action(a -> a.doc(partialDoc)))));
        }
        var bulk = es.bulk(b -> b.operations(ops).refresh(Refresh.True));
        bulk.items().forEach(it -> System.out.println("bulk partial update " + it.id() + " -> " + it.result()));
        System.out.println("p002 now: " + fields(es, "p002"));

        // 6) update_by_query: change every document that matches a query (10% off all footwear)
        var r = es.updateByQuery(u -> u.index(alias).refresh(true).conflicts(co.elastic.clients.elasticsearch._types.Conflicts.Proceed)
                .query(Common.query("{\"term\":{\"category\":\"footwear\"}}"))
                .script(s -> s.source(src -> src.scriptString("ctx._source.priceMinor = (long)(ctx._source.priceMinor * 0.9)")).lang("painless")));
        System.out.println("update_by_query: updated " + r.updated() + " footwear docs; p027 price now " + fields(es, "p027") + " (was 349900)");

        // 7) optimistic concurrency: two people edit the same document
        GetResponse<JsonData> doc = es.get(g -> g.index(alias).id("p003"), JsonData.class);
        long seq = doc.seqNo();
        long term = doc.primaryTerm();
        es.update(u -> u.index(alias).id("p003").doc(Map.of("priceMinor", 90000)).ifSeqNo(seq).ifPrimaryTerm(term), JsonData.class);          // first writer wins
        Common.expectError("stale write (second writer used an old copy)", "re-read the document and retry",
                () -> es.update(u -> u.index(alias).id("p003").doc(Map.of("priceMinor", 80000)).ifSeqNo(seq).ifPrimaryTerm(term), JsonData.class));

        // 8) external versions: ignore events that arrive OUT OF ORDER (a version guard)
        JsonData p004 = es.get(g -> g.index(alias).id("p004"), JsonData.class).source();
        es.index(i -> i.index(alias).id("p004").version(5L).versionType(VersionType.External).document(p004));
        Common.expectError("older version (3) after newer (5)", "this is the point: the old event is ignored",
                () -> es.index(i -> i.index(alias).id("p004").version(3L).versionType(VersionType.External).document(p004)));
    }
}
