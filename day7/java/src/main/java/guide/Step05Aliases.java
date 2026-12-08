package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import jakarta.json.JsonObject;
import java.io.StringReader;
import java.util.ArrayList;
import java.util.List;

/**
 * Lesson 5 (Search Admin): aliases = a nickname that points at one or more real indexes.
 *
 * Your app always talks to the nickname ("guide_products"). Behind it you can swap the real index in one atomic step,
 * so a re-build or mapping change has ZERO downtime. This is the usual way to reindex a live system.
 * REST:  POST /_aliases {"actions":[{"add":...},{"remove":...}]}     GET /_alias/guide_products
 * Run:   mvn -q compile exec:java "-Dexec.mainClass=guide.Step05Aliases"
 */
public class Step05Aliases {
    public static void main(String[] args) throws Exception {
        Common.run(Step05Aliases::lesson);
    }

    static List<String> pointsTo(ElasticsearchClient es, String alias) throws Exception {
        return new ArrayList<>(es.indices().getAlias(g -> g.name(alias)).aliases().keySet());
    }

    static void swap(ElasticsearchClient es, String alias, String from, String to) throws Exception {
        es.indices().updateAliases(u -> u.withJson(new StringReader(
                "{\"actions\":[{\"remove\":{\"index\":\"" + from + "\",\"alias\":\"" + alias + "\"}},{\"add\":{\"index\":\"" + to + "\",\"alias\":\"" + alias + "\"}}]}")));
    }

    static void lesson(ElasticsearchClient es) throws Exception {
        String alias = Common.guard("guide_products");
        String v1 = Common.guard("guide_products_v1");
        String v2 = Common.guard("guide_products_v2");
        for (String idx : new String[] {v1, v2}) {
            if (es.indices().exists(e -> e.index(idx)).value()) {
                es.indices().delete(d -> d.index(idx));
            }
        }
        List<JsonObject> all = Common.loadProducts();

        // 1) v1 holds the first 20 products; the alias points to it
        Loader.createIndex(es, v1);
        Loader.bulkIndex(es, v1, all.subList(0, 20), true);
        es.indices().putAlias(a -> a.index(v1).name(alias));
        System.out.println("alias -> " + pointsTo(es, alias));
        System.out.println("count via alias: " + es.count(c -> c.index(alias)).count());

        // 2) build v2 beside it (pretend we changed the mapping) and fill it with all 60
        Loader.createIndex(es, v2);
        Loader.bulkIndex(es, v2, all, true);
        System.out.println("v2 built; the app still reads v1 (count via alias: " + es.count(c -> c.index(alias)).count() + ")");

        // 3) the swap: both actions happen atomically, no moment without an alias
        swap(es, alias, v1, v2);
        System.out.println("after swap -> " + pointsTo(es, alias) + "  count: " + es.count(c -> c.index(alias)).count());

        // 4) rollback is the same swap the other way round
        swap(es, alias, v2, v1);
        System.out.println("rolled back -> " + pointsTo(es, alias) + "  count: " + es.count(c -> c.index(alias)).count());

        // 5) filtered alias: a saved filter, a 'view'
        es.indices().putAlias(a -> a.index(v2).name(Common.guard("guide_outerwear_only")).filter(f -> f.term(t -> t.field("category").value("outerwear"))));
        System.out.println("filtered alias count: " + es.count(c -> c.index("guide_outerwear_only")).count() + " (only category=outerwear)");

        // 6) write alias: with several indexes behind one alias, say which one accepts writes
        es.indices().updateAliases(u -> u.withJson(new StringReader(
                "{\"actions\":[{\"add\":{\"index\":\"" + v1 + "\",\"alias\":\"" + alias + "\",\"is_write_index\":false}},"
                        + "{\"add\":{\"index\":\"" + v2 + "\",\"alias\":\"" + alias + "\",\"is_write_index\":true}}]}")));
        es.indices().getAlias(g -> g.name(alias)).aliases().forEach((idx, v) ->
                System.out.println("  " + idx + " -> is_write_index=" + v.aliases().get(alias).isWriteIndex()));

        for (String idx : new String[] {v1, v2}) {
            es.indices().delete(d -> d.index(idx));
        }
    }
}
