package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.BulkRequest;
import co.elastic.clients.elasticsearch.core.BulkResponse;
import co.elastic.clients.elasticsearch.core.bulk.BulkResponseItem;
import jakarta.json.JsonObject;
import java.io.IOException;
import java.io.StringReader;
import java.util.List;

/** Builds the shared product index so lessons 7-13 can run on their own.  alias guide_products -> index guide_products_v1 */
public final class Loader {
    public static final String ALIAS = Common.guard("guide_products");
    public static final String INDEX_V1 = Common.guard("guide_products_v1");

    private Loader() {}

    /** {"settings": ..., "mappings": ...}: the finished definition (see schema.json, same as python/schema.py). */
    public static void createIndex(ElasticsearchClient es, String index) throws IOException {
        es.indices().create(c -> c.index(index).withJson(new StringReader(Common.resource("schema.json"))));
    }

    /** The bulk API is a flat list of operations; the client builds the action line + document line for you. */
    public static BulkResponse bulkIndex(ElasticsearchClient es, String index, List<JsonObject> docs, boolean refresh) throws IOException {
        BulkRequest.Builder br = new BulkRequest.Builder().refresh(refresh ? co.elastic.clients.elasticsearch._types.Refresh.True : co.elastic.clients.elasticsearch._types.Refresh.False);
        for (JsonObject d : docs) {
            br.operations(op -> op.index(i -> i.index(index).id(d.getString("id")).document(Common.doc(d))));
        }
        return es.bulk(br.build());
    }

    /** Drop and rebuild guide_products_v1 and point the alias at it. Returns {indexed, errors}. */
    public static int[] build(ElasticsearchClient es, int batchSize, boolean verbose) throws IOException {
        if (es.indices().exists(e -> e.index(INDEX_V1)).value()) {
            es.indices().delete(d -> d.index(INDEX_V1));
        }
        createIndex(es, INDEX_V1);
        List<JsonObject> docs = Common.loadProducts();
        int indexed = 0;
        int errors = 0;
        for (int i = 0; i < docs.size(); i += batchSize) {
            List<JsonObject> batch = docs.subList(i, Math.min(i + batchSize, docs.size()));
            BulkResponse resp = bulkIndex(es, INDEX_V1, batch, false);
            for (BulkResponseItem item : resp.items()) {
                if (item.error() != null) {
                    errors++;
                } else {
                    indexed++;
                }
            }
            if (verbose) {
                System.out.printf("  batch %d: sent %d, errors so far %d%n", i / batchSize + 1, batch.size(), errors);
            }
        }
        es.indices().refresh(r -> r.index(INDEX_V1));          // make the new documents searchable NOW
        es.indices().putAlias(a -> a.index(INDEX_V1).name(ALIAS));
        return new int[] {indexed, errors};
    }

    public static void ensure(ElasticsearchClient es) throws IOException {
        if (!es.indices().existsAlias(a -> a.name(ALIAS)).value()) {
            build(es, 20, false);
        }
    }
}
