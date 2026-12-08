package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.explain.ExplanationDetail;
import co.elastic.clients.json.JsonData;
import java.util.List;

/**
 * Lesson 14 (Shopper / Analyst): RELEVANCE. Why is result A above result B, and how do I change it?
 *
 * BM25 in plain words. Each matching WORD in a document earns points. More points when:
 *    the word is RARE across all documents          (idf: 'poncho' is worth more than 'rain' if fewer products contain it)
 *    the word appears MORE times in this document   (tf, with diminishing returns)
 *    the field is SHORT                             (length norm: one hit in a 2-word name beats one hit in a 30-word description)
 * The document's score is the sum over the query words. You can read the maths with the explain API.
 * REST:  GET /guide_products_v1/_explain/p002 {"query": {...}}        POST _search {"explain": true}
 * Run:   mvn -q compile exec:java "-Dexec.mainClass=guide.Step14Relevance"
 */
public class Step14Relevance {
    public static void main(String[] args) throws Exception {
        Common.run(Step14Relevance::lesson);
    }

    /** Print an explanation tree: each line is 'points  what produced them'. */
    static void tree(ExplanationDetail node, int depth, int limit) {
        String d = node.description();
        System.out.printf("%s%.3f  %s%n", "  ".repeat(depth), node.value(), d.substring(0, Math.min(96, d.length())));
        if (depth < limit) {
            for (ExplanationDetail child : node.details()) {
                tree(child, depth + 1, limit);
            }
        }
    }

    static void lesson(ElasticsearchClient es) throws Exception {
        Loader.build(es, 20, false);      // a fresh, known index, so your scores match the guide

        System.out.println("=== A. Read a score: why does 'Denim Jacket' (p005) beat 'Trailwind Waterproof Jacket' (p001) for the query 'jacket'?");
        for (String pid : new String[] {"p005", "p001"}) {
            var exp = es.explain(e -> e.index(Loader.INDEX_V1).id(pid).query(Common.query("{\"match\":{\"name\":\"jacket\"}}")));
            System.out.println("\n--- " + pid);
            var root = exp.explanation();
            System.out.printf("%.3f  %s%n", root.value(), root.description());
            for (ExplanationDetail c : root.details()) {
                tree(c, 0, 4);
            }
        }
        System.out.println("""

                Same idf (same word), same freq (the word appears once). The difference is inside tf: it divides by a term that grows with the
                field length (dl). 'Denim Jacket' has dl=2, 'Trailwind Waterproof Jacket' has dl=3, so the shorter name scores higher.
                Short fields concentrate meaning. This is why 'name' ranks well and a long description ranks poorly.
                (N counts documents in the index INCLUDING deleted ones that have not been merged away yet, so after many updates your
                 numbers drift slightly. Never hard-code scores in tests.)""");

        System.out.println("\n=== B. Boost: tell Elasticsearch that a hit in the NAME is worth more than a hit in the DESCRIPTION");
        for (String[] variant : new String[][] {{"equal weight", "\"name\",\"description\""}, {"name^5", "\"name^5\",\"description\""}}) {
            Common.hits(es, Loader.ALIAS, "query 'cover', fields = [" + variant[1] + "]  (" + variant[0] + ")",
                    "{\"size\":4,\"_source\":[\"name\"],\"query\":{\"multi_match\":{\"query\":\"cover\",\"fields\":[" + variant[1] + "]}}}");
        }
        System.out.println("With equal weight, a Cotton Bedsheet that merely MENTIONS 'cover' in its description outranks the Phone Cover that is NAMED 'cover'.");
        System.out.println("With name^5 the Phone Cover moves up to 2nd and the bedsheet drops to 3rd. Change one number, re-run, compare: that is tuning.");

        System.out.println("\n=== C. Filter vs must: both exclude, but only 'must' adds to the score");
        String cheap = "{\"range\":{\"priceMinor\":{\"lte\":200000}}}";
        String[][] variants = {{"price range in MUST  ", "{\"bool\":{\"must\":[{\"match\":{\"name\":\"jacket\"}}," + cheap + "]}}"},
                {"price range in FILTER", "{\"bool\":{\"must\":[{\"match\":{\"name\":\"jacket\"}}],\"filter\":[" + cheap + "]}}"}};
        for (String[] v : variants) {
            var r = Common.search(es, Loader.ALIAS, "{\"size\":3,\"_source\":[\"name\"],\"query\":" + v[1] + "}");
            System.out.print("  " + v[0] + ": ");
            r.hits().hits().forEach(h -> System.out.printf("(%s, %.3f) ", h.id(), h.score()));
            System.out.println();
        }
        System.out.println("The range clause as a must adds a constant 1.0 to every score and gets in the way of reading scores; as a filter it is free and cached.");
        System.out.println("Rule: words the shopper typed -> must/should (they rank). Yes/no conditions (price, stock, category) -> filter.");

        System.out.println("\n=== D. explain:true on a whole search: every hit carries its own explanation");
        var r = es.search(s -> s.index(Loader.ALIAS).size(1).explain(true).source(src -> src.filter(f -> f.includes("name")))
                .query(Common.query("{\"match\":{\"name\":\"waterproof jacket\"}}")), JsonData.class);
        var hit = r.hits().hits().get(0);
        System.out.printf("  top hit %s %s  score %.3f%n", hit.id(), Common.source(hit).getString("name"), hit.score());
        System.out.printf("  %.3f  %s%n", hit.explanation().value(), hit.explanation().description());
    }
}
