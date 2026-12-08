package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.ExplainResponse;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.elasticsearch.core.search.Hit;
import co.elastic.clients.json.JsonData;
import java.util.List;

/**
 * Lesson 10 (Shopper / Analyst): the queries you will use 95% of the time.
 *
 * Two kinds of clause:  QUERY context  = "how well does it match?" -> produces a _score, used for ranking
 *                       FILTER context = "does it match, yes or no?" -> no score, cached, faster (price, category, stock)
 * REST:  POST /guide_products/_search {"query": {...}}
 * Run:   mvn -q compile exec:java "-Dexec.mainClass=guide.Step10Queries"
 *
 * Each search body below is the SAME JSON you would paste in Kibana Dev Console.
 */
public class Step10Queries {
    static final String SRC = "\"_source\":[\"name\",\"brand\",\"category\",\"priceMinor\"]";

    public static void main(String[] args) throws Exception {
        Common.run(Step10Queries::lesson);
    }

    /** Wraps a query (and optional extra top-level parts such as sort) into a full search body and prints the hits. */
    static SearchResponse<JsonData> run(ElasticsearchClient es, String title, String query, int size, String extra) throws Exception {
        String body = "{\"size\":" + size + "," + SRC + (query == null ? "" : ",\"query\":" + query) + (extra == null ? "" : "," + extra) + "}";
        return Common.hits(es, Loader.ALIAS, title, body);
    }

    static SearchResponse<JsonData> run(ElasticsearchClient es, String title, String query) throws Exception {
        return run(es, title, query, 5, null);
    }

    static void lesson(ElasticsearchClient es) throws Exception {
        Loader.build(es, 20, false);      // a fresh, known index, so your scores match the guide (updates and deletes shift scores slightly)

        // 1. match: analyze the query text, find documents sharing ANY token (OR by default)
        run(es, "1a match 'rain jackets'  (OR: 'rain' OR 'jacket', stemmed)", "{\"match\":{\"name\":\"rain jackets\"}}");
        run(es, "1b match 'waterproof jacket' with operator AND (both words)", "{\"match\":{\"name\":{\"query\":\"waterproof jacket\",\"operator\":\"and\"}}}");
        run(es, "1c match with minimum_should_match 2 of 3", "{\"match\":{\"name\":{\"query\":\"wireless noise headphones\",\"minimum_should_match\":2}}}");

        // 2. match_phrase: words must appear next to each other, in order
        // (we pin analyzer=name_english so the synonym list from lesson 4 does not widen this demo)
        run(es, "2a match_phrase 'rain coat'", "{\"match_phrase\":{\"name\":{\"query\":\"rain coat\",\"analyzer\":\"name_english\"}}}");
        run(es, "2b match 'coat rain' (order ignored)", "{\"match\":{\"name\":{\"query\":\"coat rain\",\"operator\":\"and\"}}}");
        run(es, "2c match_phrase 'coat rain' (wrong order)", "{\"match_phrase\":{\"name\":{\"query\":\"coat rain\",\"analyzer\":\"name_english\"}}}");

        // 3. multi_match: several fields. best_fields = all words in ONE field; cross_fields = words may be spread over fields
        run(es, "3a multi_match best_fields AND 'drizzle poncho' (fields name+brand)",
                "{\"multi_match\":{\"query\":\"drizzle poncho\",\"fields\":[\"name\",\"brand\"],\"type\":\"best_fields\",\"operator\":\"and\",\"analyzer\":\"standard\"}}");
        run(es, "3b multi_match cross_fields AND 'drizzle poncho'",
                "{\"multi_match\":{\"query\":\"drizzle poncho\",\"fields\":[\"name\",\"brand\"],\"type\":\"cross_fields\",\"operator\":\"and\",\"analyzer\":\"standard\"}}");
        System.out.println("   (cross_fields only blends fields that use the SAME analyzer. 'name' and 'brand' differ here, so we pass analyzer=standard; without it: 0 hits.)");
        run(es, "3c boosting: name^3 counts triple ('jacket' in name vs description)", "{\"multi_match\":{\"query\":\"jacket\",\"fields\":[\"name^3\",\"description\"]}}");

        // 4. term / terms: EXACT value, no analysis. Use on keyword/number/boolean fields, not on text
        run(es, "4a term category=audio", "{\"term\":{\"category\":\"audio\"}}", 3, null);
        run(es, "4b terms category in [bags, fitness]", "{\"terms\":{\"category\":[\"bags\",\"fitness\"]}}", 3, null);
        run(es, "4c term on a TEXT field with a capital: finds nothing", "{\"term\":{\"name\":\"Rain\"}}", 3, null);

        // 5. range: numbers and dates. Money is paise: 1000 rupees = 100000
        run(es, "5 range price 1000..1500 rupees", "{\"range\":{\"priceMinor\":{\"gte\":100000,\"lte\":150000}}}", 20, null);

        // 6. bool: must = AND and scores | filter = AND, no score | should = optional, adds score | must_not = exclude
        run(es, "6 bool: jackets, under Rs 2000, in stock, not Nimbus, prefer 'rain'", """
                {"bool":{
                  "must":[{"match":{"name":"jacket"}}],
                  "filter":[{"range":{"priceMinor":{"lte":200000}}},{"term":{"inStock":true}}],
                  "must_not":[{"term":{"brand.keyword":"Nimbus"}}],
                  "should":[{"match":{"description":"rain"}}]}}""");

        // 7. fuzzy: tolerate typos (edit distance)
        run(es, "7a match 'jaket' without fuzziness", "{\"match\":{\"name\":\"jaket\"}}");
        run(es, "7b match 'jaket' fuzziness AUTO", "{\"match\":{\"name\":{\"query\":\"jaket\",\"fuzziness\":\"AUTO\"}}}");

        // 8. search-as-you-type: name.sayt holds edge ngrams (lesson 4)
        run(es, "8a autocomplete 'waterp'", "{\"match\":{\"name.sayt\":\"waterp\"}}");
        run(es, "8b autocomplete 'head'", "{\"match\":{\"name.sayt\":\"head\"}}");

        // 9. synonyms (search analyzer expands the query)
        run(es, "9 'poncho' also finds raincoats through shop_synonyms", "{\"match\":{\"name\":\"poncho\"}}");

        // 10. sort and pagination
        String sort = "\"sort\":[{\"priceMinor\":\"asc\"},{\"id\":\"asc\"}]";
        run(es, "10a sort by price ascending", "{\"match_all\":{}}", 3, sort);
        run(es, "10b page 2 with from/size (from=3,size=3)", "{\"match_all\":{}}", 3, sort + ",\"from\":3");
        SearchResponse<JsonData> page1 = Common.search(es, Loader.ALIAS, "{\"size\":3," + SRC + ",\"query\":{\"match_all\":{}}," + sort + "}");
        List<co.elastic.clients.elasticsearch._types.FieldValue> last = page1.hits().hits().get(2).sort();
        String cursor = last.get(0).longValue() + ",\"" + last.get(1).stringValue() + "\"";
        run(es, "10c search_after (the cursor from page 1's last hit): next 3", "{\"match_all\":{}}", 3, sort + ",\"search_after\":[" + cursor + "]");
        System.out.println("from/size is fine for the first few pages; deep paging uses search_after (from+size is capped at 10,000).");

        // 11. highlight: show WHY it matched
        SearchResponse<JsonData> hl = Common.search(es, Loader.ALIAS, """
                {"size":3,"_source":["name"],"query":{"match":{"description":"rain"}},
                 "highlight":{"fields":{"description":{}},"pre_tags":["<<"],"post_tags":[">>"]}}""");
        System.out.println("\n=== 11 highlight");
        for (Hit<JsonData> h : hl.hits().hits()) {
            System.out.println("  " + Common.source(h).getString("name") + " -> " + h.highlight().get("description").get(0));
        }

        // 12. function_score: nudge popular items up (here: ratingCount)
        run(es, "12a plain match 'jacket'", "{\"match\":{\"name\":\"jacket\"}}", 4, null);
        run(es, "12b same + popularity nudge", """
                {"function_score":{"query":{"match":{"name":"jacket"}},
                  "functions":[{"field_value_factor":{"field":"ratingCount","modifier":"log1p","factor":0.5,"missing":0}}],"boost_mode":"sum"}}""", 4, null);

        // 13. explain: how was the score built?
        ExplainResponse<Void> exp = es.explain(e -> e.index(Loader.INDEX_V1).id("p001").query(Common.query("{\"match\":{\"name\":\"waterproof jacket\"}}")));
        System.out.printf("%n=== 13 explain p001 for 'waterproof jacket': total score %.3f%n", exp.explanation().value());
        exp.explanation().details().forEach(d -> System.out.printf("    %.3f %s%n", d.value(), d.description().substring(0, Math.min(90, d.description().length()))));

        // 14. query safety: user text only ever goes in as a VALUE
        String nasty = "jacket OR (poncho AND \\\"";
        SearchResponse<JsonData> safe = Common.search(es, Loader.ALIAS, "{\"size\":3,\"query\":{\"match\":{\"name\":\"" + nasty + "\"}}}");
        System.out.println("\n=== 14 user typed: jacket OR (poncho AND \"  -> match handled it, hits: " + safe.hits().total().value());
        Common.expectError("the same text in query_string", "prefer match / multi_match for user input; query_string lets users write query syntax",
                () -> Common.search(es, Loader.ALIAS, "{\"query\":{\"query_string\":{\"query\":\"" + nasty + "\",\"fields\":[\"name\"]}}}"));
    }
}
