package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import co.elastic.clients.json.JsonData;
import java.io.StringReader;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.stream.Collectors;

/**
 * Lesson 4b (Search Admin): ONE SENTENCE, THROUGH THE MAPPING. What is stored, and which searches match?
 *
 * Two indexes get the SAME two products:
 *    guide_walk_english   our mapping from schema.json (english analyzer: stems, drops 's, folds accents, synonyms at search time)
 *    guide_walk_standard  the lazy default (standard analyzer: lowercases and splits, nothing more)
 * Then the same searches run against both, so you can SEE what the analyzer changes.
 * REST:  PUT /guide_walk_standard {...}   POST /_analyze   POST /guide_walk_english/_search
 * Run:   mvn -q compile exec:java "-Dexec.mainClass=guide.Step04bSentenceWalkthrough"
 */
public class Step04bSentenceWalkthrough {
    public static void main(String[] args) throws Exception {
        Common.run(Step04bSentenceWalkthrough::lesson);
    }

    static void lesson(ElasticsearchClient es) throws Exception {
        String english = Common.guard("guide_walk_english");
        String standard = Common.guard("guide_walk_standard");
        Map<String, String> docs = new LinkedHashMap<>();
        docs.put("1", "Men's Waterproof Rain-Jacket, 20% OFF!");
        docs.put("2", "Café Wireless Earphones");

        for (String name : new String[] {english, standard}) {
            if (es.indices().exists(e -> e.index(name)).value()) {
                es.indices().delete(d -> d.index(name));
            }
        }
        Loader.createIndex(es, english);
        es.indices().create(c -> c.index(standard).withJson(new StringReader("""
                {"settings":{"number_of_shards":1,"number_of_replicas":0},
                 "mappings":{"properties":{"name":{"type":"text","analyzer":"standard","fields":{"keyword":{"type":"keyword"}}}}}}""")));
        for (String name : new String[] {english, standard}) {
            for (var d : docs.entrySet()) {
                es.index(i -> i.index(name).id(d.getKey()).document(JsonData.fromJson("{\"name\":\"" + d.getValue() + "\"}")));
            }
            es.indices().refresh(r -> r.index(name));
        }

        System.out.println("STEP 1: what does each field STORE? (this is the inverted index: token -> which documents)");
        for (String text : docs.values()) {
            System.out.println("\n  \"" + text + "\"");
            String[][] fields = {{"english  name        ", english, "name"}, {"english  name.keyword", english, "name.keyword"},
                    {"english  name.sayt   ", english, "name.sayt"}, {"standard name        ", standard, "name"}};
            for (String[] f : fields) {
                System.out.println("    " + f[0] + " -> " + Common.analyze(es, f[1], "{\"field\":\"" + f[2] + "\",\"text\":\"" + text + "\"}"));
            }
        }

        System.out.println("\nSTEP 2: the same searches against both. Y = found the document, - = nothing");
        String[][] searches = {
                {"match  'jackets' (plural)", "{\"match\":{\"name\":\"jackets\"}}"},
                {"match  'rain jackets' (OR)", "{\"match\":{\"name\":\"rain jackets\"}}"},
                {"match  'rain jackets' (AND)", "{\"match\":{\"name\":{\"query\":\"rain jackets\",\"operator\":\"and\"}}}"},
                {"phrase 'rain jacket'", "{\"match_phrase\":{\"name\":\"rain jacket\"}}"},
                {"phrase 'jacket rain' (reversed)", "{\"match_phrase\":{\"name\":\"jacket rain\"}}"},
                {"match  'Waterproof' (capital W)", "{\"match\":{\"name\":\"Waterproof\"}}"},
                {"match  'mens'", "{\"match\":{\"name\":\"mens\"}}"},
                {"match  'cafe' (no accent)", "{\"match\":{\"name\":\"cafe\"}}"},
                {"match  'earphone' (singular)", "{\"match\":{\"name\":\"earphone\"}}"},
                {"match  'jaket' (typo)", "{\"match\":{\"name\":\"jaket\"}}"},
                {"match  'jaket' + fuzziness AUTO", "{\"match\":{\"name\":{\"query\":\"jaket\",\"fuzziness\":\"AUTO\"}}}"},
                {"term   name.keyword = full text", "{\"term\":{\"name.keyword\":\"" + docs.get("1") + "\"}}"},
                {"term   name.keyword = 'rain'", "{\"term\":{\"name.keyword\":\"rain\"}}"},
                {"match  name.sayt 'waterp'", "{\"match\":{\"name.sayt\":\"waterp\"}}"}};
        System.out.printf("%n  %-34s %-10s %-10s%n", "search", "english", "standard");
        for (String[] s : searches) {
            StringBuilder row = new StringBuilder(String.format("  %-34s", s[0]));
            for (String index : new String[] {english, standard}) {
                if (index.equals(standard) && s[1].contains("sayt")) {
                    row.append(String.format(" %-10s", "n/a"));           // the standard index has no name.sayt field at all
                    continue;
                }
                SearchResponse<JsonData> r = Common.search(es, index, "{\"query\":" + s[1] + "}");
                String ids = r.hits().hits().stream().map(h -> h.id()).collect(Collectors.joining(","));
                row.append(String.format(" %-10s", ids.isEmpty() ? "-" : "Y " + ids));
            }
            System.out.println(row);
        }
        System.out.println("\n(How to read it: see the explanation under STEP 2 in the guide, lesson 4b.)");
        for (String name : new String[] {english, standard}) {
            es.indices().delete(d -> d.index(name));
        }
    }
}
