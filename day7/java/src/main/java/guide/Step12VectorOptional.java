package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.elasticsearch.core.BulkRequest;
import co.elastic.clients.json.JsonData;
import jakarta.json.Json;
import jakarta.json.JsonArrayBuilder;
import jakarta.json.JsonObject;
import java.io.StringReader;
import java.util.List;

/**
 * Lesson 12 (OPTIONAL): meaning-based search with vectors (kNN) and HYBRID = keywords + vectors in one request.
 *
 * Keywords find the words you typed. A vector search finds documents that MEAN something similar
 * ("keep me dry in monsoon" -> rain coat) even when no word is shared.
 * This lesson uses a TOY embedder (ToyEmbedder.java: no API key, no download). Its numbers are NOT real-model quality;
 * it only teaches the plumbing. For real embeddings use an embeddings API or a local model.
 * REST:  PUT mapping {"type":"dense_vector","dims":64,"similarity":"cosine"}     POST _search {"knn": {...}, "query": {...}}
 * Run:   mvn -q compile exec:java "-Dexec.mainClass=guide.Step12VectorOptional"
 */
public class Step12VectorOptional {
    public static void main(String[] args) throws Exception {
        Common.run(Step12VectorOptional::lesson);
    }

    static String vectorJson(List<Float> v) {
        return v.toString();                                   // [0.1, -0.2, ...] is already valid JSON
    }

    static void lesson(ElasticsearchClient es) throws Exception {
        String name = Common.guard("guide_vectors");
        String field = ToyEmbedder.fieldName();                // model name + size inside the field name
        if (es.indices().exists(e -> e.index(name)).value()) {
            es.indices().delete(d -> d.index(name));
        }
        Loader.createIndex(es, name);
        // int8_hnsw: about 4x less memory, a small precision loss
        es.indices().putMapping(m -> m.index(name).withJson(new StringReader(
                "{\"properties\":{\"" + field + "\":{\"type\":\"dense_vector\",\"dims\":" + ToyEmbedder.DIMS
                        + ",\"index\":true,\"similarity\":\"cosine\",\"index_options\":{\"type\":\"int8_hnsw\"}}}}")));

        BulkRequest.Builder br = new BulkRequest.Builder().refresh(Refresh.True);
        for (JsonObject d : Common.loadProducts()) {
            String text = d.getString("name") + ". " + d.getString("brand") + ". " + d.getString("category") + ". " + d.getString("description");
            JsonData doc = JsonData.fromJson(d.toString().replaceFirst("\\}$", ",\"" + field + "\":" + vectorJson(ToyEmbedder.embed(text)) + "}"));
            br.operations(op -> op.index(i -> i.index(name).id(d.getString("id")).document(doc)));
        }
        es.bulk(br.build());
        System.out.println("indexed " + es.count(c -> c.index(name)).count() + " products with vectors of " + ToyEmbedder.DIMS + " dimensions");

        for (String q : new String[] {"rain coat", "something to keep me dry in monsoon"}) {
            System.out.println("\n##### query: \"" + q + "\"");
            String v = vectorJson(ToyEmbedder.embed(q));
            String knn = "\"knn\":{\"field\":\"" + field + "\",\"query_vector\":" + v + ",\"k\":5,\"num_candidates\":50";
            String keyword = "\"query\":{\"match\":{\"name\":\"" + q + "\"}}";
            Common.hits(es, name, "keywords only (BM25)", "{\"size\":5,\"_source\":[\"name\"]," + keyword + "}");
            Common.hits(es, name, "vectors only (kNN)", "{\"size\":5,\"_source\":[\"name\"]," + knn + "}}");
            Common.hits(es, name, "hybrid (both in ONE request; scores are added; knn boost 10)",
                    "{\"size\":5,\"_source\":[\"name\"]," + keyword + "," + knn + ",\"boost\":10}}");
        }
        System.out.println("\nIf the embedding service is down, run the keyword half alone: search should degrade, not fail.");
        es.indices().delete(d -> d.index(name));
    }
}
