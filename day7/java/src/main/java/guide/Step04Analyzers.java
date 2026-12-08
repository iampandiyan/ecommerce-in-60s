package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;

/**
 * Lesson 4 (Search Admin): analyzers = how text becomes tokens.
 *
 * analyzer = char_filters (clean raw text)  ->  ONE tokenizer (cut into pieces)  ->  token filters (change each piece)
 * Search finds documents whose TOKENS equal the query's tokens, so the analyzer decides what matches.
 * REST:  POST /_analyze {"analyzer":"english","text":"..."}      (needs no index at all)
 * Run:   mvn -q compile exec:java "-Dexec.mainClass=guide.Step04Analyzers"
 */
public class Step04Analyzers {
    public static void main(String[] args) throws Exception {
        Common.run(Step04Analyzers::lesson);
    }

    static void row(ElasticsearchClient es, String index, String label, String body) throws Exception {
        System.out.printf("  %-34s %s%n", label, Common.analyze(es, index, body));
    }

    static void lesson(ElasticsearchClient es) throws Exception {
        String sentence = "Men's Waterproof Rain-Jackets, 20% OFF!";
        System.out.println("\n=== Built-in analyzers on:  \"" + sentence + "\"");
        for (String a : new String[] {"standard", "simple", "whitespace", "keyword", "stop", "english"}) {
            row(es, null, a, "{\"analyzer\":\"" + a + "\",\"text\":\"" + sentence + "\"}");
        }
        System.out.println("""

                standard    the default: splits on word boundaries, lowercases, drops punctuation
                simple      splits at anything that is not a letter (the digits 20 vanish!), lowercases
                whitespace  splits only on spaces, keeps case and punctuation
                keyword     does nothing: the whole text is ONE token (for ids, exact values)
                stop        like simple, then removes common words (the, a, of ...)
                english     standard + possessive removal + stop words + stemming (jackets -> jacket)""");

        System.out.println("\n=== Tokenizers alone (no filters)");
        row(es, null, "standard", "{\"tokenizer\":\"standard\",\"text\":\"Rain-Jacket (blue)\"}");
        row(es, null, "whitespace", "{\"tokenizer\":\"whitespace\",\"text\":\"Rain-Jacket (blue)\"}");
        row(es, null, "keyword", "{\"tokenizer\":\"keyword\",\"text\":\"Rain-Jacket (blue)\"}");
        row(es, null, "pattern split on -", "{\"tokenizer\":{\"type\":\"pattern\",\"pattern\":\"-\"},\"text\":\"red-blue-green\"}");
        row(es, null, "ngram 2..3", "{\"tokenizer\":{\"type\":\"ngram\",\"min_gram\":2,\"max_gram\":3},\"text\":\"jack\"}");
        row(es, null, "edge_ngram 2..5", "{\"tokenizer\":{\"type\":\"edge_ngram\",\"min_gram\":2,\"max_gram\":5,\"token_chars\":[\"letter\"]},\"text\":\"jacket\"}");

        System.out.println("\n=== Token filters (tokenizer standard + one filter)");
        row(es, null, "lowercase", "{\"tokenizer\":\"standard\",\"filter\":[\"lowercase\"],\"text\":\"Rain JACKET\"}");
        row(es, null, "asciifolding (Café -> Cafe)", "{\"tokenizer\":\"standard\",\"filter\":[\"lowercase\",\"asciifolding\"],\"text\":\"Café crème\"}");
        row(es, null, "stop", "{\"tokenizer\":\"standard\",\"filter\":[\"lowercase\",\"stop\"],\"text\":\"the jacket of the rain\"}");
        row(es, null, "stemmer (english)", "{\"tokenizer\":\"standard\",\"filter\":[\"lowercase\",{\"type\":\"stemmer\",\"language\":\"english\"}],\"text\":\"running jackets\"}");
        row(es, null, "synonym raincoat=poncho", "{\"tokenizer\":\"standard\",\"filter\":[{\"type\":\"synonym\",\"synonyms\":[\"raincoat, poncho\"]}],\"text\":\"poncho\"}");
        row(es, null, "html_strip char_filter", "{\"tokenizer\":\"standard\",\"char_filter\":[\"html_strip\"],\"text\":\"<b>Rain</b> coat\"}");

        // --- Use our finished index analyzers (schema.json) ----------------------------------------------------
        String name = Common.guard("guide_analyzer_demo");
        if (es.indices().exists(e -> e.index(name)).value()) {
            es.indices().delete(d -> d.index(name));
        }
        Loader.createIndex(es, name);

        System.out.println("\n=== Same text through the fields of OUR mapping (analyze with field=...)");
        for (String text : new String[] {"Men's Waterproof Rain-Jacket, 20% OFF!", "Café Wireless Earphones"}) {
            System.out.println("\n  \"" + text + "\"");
            for (String field : new String[] {"name", "name.keyword", "name.sayt"}) {
                System.out.printf("    stored in %-13s -> %s%n", field, Common.analyze(es, name, "{\"field\":\"" + field + "\",\"text\":\"" + text + "\"}"));
            }
            System.out.println("    search-time 'poncho' (synonyms)   -> " + Common.analyze(es, name, "{\"analyzer\":\"name_english_syn\",\"text\":\"poncho\"}"));
        }

        System.out.println("""

                Use-case table:
                  exact id / sku / category ........ keyword
                  product names and descriptions ... english (stemming) or standard
                  accents (Café) ................... asciifolding filter
                  autocomplete as you type ......... edge_ngram at INDEX time, plain analyzer at SEARCH time
                  'raincoat' = 'poncho' ............ synonym filter
                  other languages .................. the matching language analyzer (hindi, french ...)""");
        es.indices().delete(d -> d.index(name));
    }
}
