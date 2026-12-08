package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;
import java.io.StringReader;

/**
 * Lesson 9 (Catalog Engineer): REINDEX = copy documents from one index to another (new mapping, new settings, cleanup).
 *
 * You cannot change an existing field's type. So: create v2 with the new mapping -> _reindex v1 into v2 -> swap the alias.
 * REST:  POST /_reindex {"source":{"index":"v1"},"dest":{"index":"v2"},"script":{...}}      POST /idx/_delete_by_query
 * Run:   mvn -q compile exec:java "-Dexec.mainClass=guide.Step09Reindex"
 */
public class Step09Reindex {
    public static void main(String[] args) throws Exception {
        Common.run(Step09Reindex::lesson);
    }

    static void lesson(ElasticsearchClient es) throws Exception {
        Loader.build(es, 20, false);
        String v1 = Loader.INDEX_V1;
        String alias = Loader.ALIAS;
        String v2 = Common.guard("guide_products_v2");
        if (es.indices().exists(e -> e.index(v2)).value()) {
            es.indices().delete(d -> d.index(v2));
        }

        // new index = same definition + a rupee price (adding a field to a NEW index, before any data, is always fine)
        Loader.createIndex(es, v2);
        es.indices().putMapping(m -> m.index(v2).withJson(new StringReader("{\"properties\":{\"priceRupees\":{\"type\":\"scaled_float\",\"scaling_factor\":100}}}")));

        // copy, computing the new field on the way. waitForCompletion blocks until done (fine for small data).
        var r = es.reindex(x -> x.source(s -> s.index(v1)).dest(d -> d.index(v2)).refresh(true).waitForCompletion(true)
                .script(s -> s.source(src -> src.scriptString("ctx._source.priceRupees = ctx._source.priceMinor / 100.0")).lang("painless")));
        System.out.println("reindexed: total=" + r.total() + " created=" + r.created() + " failures=" + r.failures().size());
        System.out.println("sample v2 doc priceRupees: " + es.get(g -> g.index(v2).id("p001").sourceIncludes("priceRupees"), co.elastic.clients.json.JsonData.class).source()
                + " (priceMinor 249900)");

        // delete_by_query on the NEW index only: drop out-of-stock items before going live
        var del = es.deleteByQuery(d -> d.index(v2).refresh(true).query(Common.query("{\"term\":{\"inStock\":false}}")));
        System.out.println("delete_by_query removed " + del.deleted() + " out-of-stock docs from v2; v2 now has " + es.count(c -> c.index(v2)).count() + " docs");

        // swap: one atomic step, then rollback to leave things as we found them
        Step05Aliases.swap(es, alias, v1, v2);
        System.out.println("alias now points to " + Step05Aliases.pointsTo(es, alias) + " count " + es.count(c -> c.index(alias)).count());
        Step05Aliases.swap(es, alias, v2, v1);
        es.indices().delete(d -> d.index(v2));
        System.out.println("rolled back and removed v2. alias -> " + Step05Aliases.pointsTo(es, alias));
    }
}
