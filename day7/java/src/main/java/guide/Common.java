package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.ElasticsearchException;
import co.elastic.clients.elasticsearch._types.query_dsl.Query;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.indices.AnalyzeResponse;
import co.elastic.clients.elasticsearch.indices.analyze.AnalyzeToken;
import co.elastic.clients.elasticsearch.core.search.Hit;
import co.elastic.clients.json.JsonData;
import jakarta.json.Json;
import jakarta.json.JsonArray;
import jakarta.json.JsonObject;
import jakarta.json.JsonReader;
import java.io.IOException;
import java.io.InputStream;
import java.io.StringReader;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/**
 * Shared helpers for every Java lesson. Read this file first: it is short.
 *
 * Point at a different Elasticsearch:   set ES_URL=http://localhost:9250   (PowerShell: $env:ES_URL="http://localhost:9250")
 * Every index this guide creates starts with "guide_", so it can never clash with your real indexes.
 *
 * Style used in the lessons: big JSON bodies (mapping, settings, queries) are written as JSON text blocks, exactly as
 * in the REST tab of the guide, and handed to the client with withJson(...). Short requests use the typed builders.
 */
public final class Common {
    public static final String ES_URL = System.getenv().getOrDefault("ES_URL", "http://localhost:9200");
    public static final String PREFIX = "guide_";

    static {
        // print UTF-8 so "Café" is not shown as "Caf?" (on Windows also run:  chcp 65001  in the same terminal)
        System.setOut(new java.io.PrintStream(new java.io.FileOutputStream(java.io.FileDescriptor.out), true, java.nio.charset.StandardCharsets.UTF_8));
    }

    private Common() {}

    public static ElasticsearchClient client() {
        return ElasticsearchClient.of(b -> b.host(ES_URL));
    }

    /** Every lesson body is run through this: it opens the client, runs the lesson, and ALWAYS closes the client
     *  (an open client keeps background threads alive and the program would never exit). */
    public static void run(EsBody body) throws Exception {
        try (ElasticsearchClient es = client()) {
            body.run(es);
        }
    }

    @FunctionalInterface
    public interface EsBody {
        void run(ElasticsearchClient es) throws Exception;
    }

    /** Refuse to touch any index whose name does not start with guide_ (protects real data). */
    public static String guard(String name) {
        if (!name.startsWith(PREFIX)) {
            throw new IllegalArgumentException("this guide only touches indexes starting with '" + PREFIX + "', not '" + name + "'");
        }
        return name;
    }

    // ------------------------------------------------------------------ JSON helpers

    public static JsonObject parse(String json) {
        try (JsonReader r = Json.createReader(new StringReader(json))) {
            return r.readObject();
        }
    }

    public static String resource(String name) {
        try (InputStream in = Common.class.getResourceAsStream("/" + name)) {
            if (in == null) {
                throw new IllegalStateException("missing resource " + name);
            }
            return new String(in.readAllBytes(), StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    /** A query written as REST JSON, e.g. query("{\"match\":{\"name\":\"rain\"}}"). */
    public static Query query(String json) {
        return Query.of(q -> q.withJson(new StringReader(json)));
    }

    /** The 60 sample products plus three extra fields (boolean, date, popularity), same rule as the Python side. */
    public static List<JsonObject> loadProducts() {
        JsonArray array;
        try (JsonReader r = Json.createReader(new StringReader(resource("products.json")))) {
            array = r.readArray();
        }
        List<JsonObject> out = new ArrayList<>();
        for (int i = 0; i < array.size(); i++) {
            JsonObject p = array.getJsonObject(i);
            int n = Integer.parseInt(p.getString("id").substring(1));
            out.add(Json.createObjectBuilder(p)
                    .add("inStock", n % 7 != 0)
                    .add("ratingCount", (n * 37) % 200)
                    .add("createdAt", String.format("2026-0%d-%d", 1 + n % 9, 10 + n % 18))
                    .build());
        }
        return out;
    }

    public static JsonData doc(JsonObject o) {
        return JsonData.fromJson(o.toString());
    }

    public static JsonObject source(Hit<JsonData> h) {
        return h.source() == null ? Json.createObjectBuilder().build() : h.source().toJson().asJsonObject();
    }

    // ------------------------------------------------------------------ requests written as REST JSON

    /** POST /index/_search with a JSON body, exactly as in the REST tab of the guide. */
    public static SearchResponse<JsonData> search(ElasticsearchClient es, String index, String body) throws IOException {
        return es.search(s -> s.index(index).withJson(new StringReader(body)), JsonData.class);
    }

    /** POST /_analyze (or /index/_analyze when index != null) with a JSON body; returns the tokens. */
    public static List<String> analyze(ElasticsearchClient es, String index, String body) throws IOException {
        AnalyzeResponse r = es.indices().analyze(a -> {
            if (index != null) {
                a.index(index);
            }
            return a.withJson(new StringReader(body));
        });
        return r.tokens().stream().map(AnalyzeToken::token).toList();
    }

    public static long count(ElasticsearchClient es, String index, String queryJson) throws IOException {
        return es.count(c -> c.index(index).query(query(queryJson))).count();
    }

    /** Run a search and print its hits (id, score, name). */
    public static SearchResponse<JsonData> hits(ElasticsearchClient es, String index, String title, String body) throws IOException {
        SearchResponse<JsonData> r = search(es, index, body);
        printHits(title, r);
        return r;
    }

    // ------------------------------------------------------------------ printing

    public static void show(String title, Object value) {
        System.out.println("\n=== " + title);
        System.out.println(value);
    }

    public static void printHits(String title, SearchResponse<JsonData> r) {
        System.out.printf("%n=== %s  (total %d, took %d ms)%n", title, r.hits().total().value(), r.took());
        for (Hit<JsonData> h : r.hits().hits()) {
            String name = source(h).containsKey("name") ? source(h).getString("name") : "";
            String score = h.score() == null ? "None" : String.format("%.3f", h.score());
            System.out.printf("  %s  %7s  %s%n", h.id(), score, name);
        }
    }

    /** Run something that is EXPECTED to fail and print the error type and reason (status, type, reason). */
    public static void expectError(String title, String fix, ThrowingRunnable r) {
        try {
            r.run();
            System.out.println("\n[" + title + "] (no error?)");
        } catch (ElasticsearchException e) {
            // the useful text is usually in the ROOT CAUSE (the top-level reason can be a generic "all shards failed")
            var root = e.error().rootCause().isEmpty() ? e.error() : e.error().rootCause().get(0);
            String reason = root.reason() == null ? "" : root.reason();
            System.out.printf("%n[%s]%n  status : %d%n  type   : %s%n  reason : %s%n  FIX    : %s%n",
                    title, e.status(), root.type(), reason.substring(0, Math.min(160, reason.length())), fix);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    @FunctionalInterface
    public interface ThrowingRunnable {
        void run() throws IOException;
    }
}
