package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.json.JsonData;
import java.io.StringReader;

/**
 * Lesson 3 (Search Admin): mapping = the type of every field.
 *
 * Key idea:  text    -> split into words (tokens) and searched by word       ("Rain Jacket" matches "rain")
 *            keyword -> kept as ONE exact value, for filters, sorting, facets  ("outerwear" matches only "outerwear")
 * REST:  PUT /guide_mapping_demo {mappings}   PUT /guide_mapping_demo/_mapping {new field}   GET /guide_mapping_demo/_mapping
 * Run:   mvn -q compile exec:java "-Dexec.mainClass=guide.Step03Mapping"
 */
public class Step03Mapping {
    public static void main(String[] args) throws Exception {
        Common.run(Step03Mapping::lesson);
    }

    static void lesson(ElasticsearchClient es) throws Exception {
        String name = Common.guard("guide_mapping_demo");
        if (es.indices().exists(e -> e.index(name)).value()) {
            es.indices().delete(d -> d.index(name));
        }

        es.indices().create(c -> c.index(name).withJson(new StringReader("""
                {"settings": {"number_of_shards": 1, "number_of_replicas": 0},
                 "mappings": {
                   "dynamic": "strict",
                   "properties": {
                     "name":         {"type": "text", "fields": {"keyword": {"type": "keyword"}}},
                     "category":     {"type": "keyword"},
                     "priceMinor":   {"type": "long"},
                     "inStock":      {"type": "boolean"},
                     "createdAt":    {"type": "date", "format": "yyyy-MM-dd"},
                     "internalNote": {"type": "text", "index": false},
                     "dimensions":   {"properties": {"widthCm": {"type": "float"}, "heightCm": {"type": "float"}}}
                   }}}""")));

        es.index(i -> i.index(name).id("1").refresh(Refresh.True).document(JsonData.fromJson("""
                {"name":"Rain Jacket","category":"outerwear","priceMinor":249900,"inStock":true,"createdAt":"2026-03-14",
                 "internalNote":"supplier X","dimensions":{"widthCm":40.5,"heightCm":60}}""")));

        System.out.println("match name 'rain'            -> " + Common.count(es, name, "{\"match\":{\"name\":\"rain\"}}") + "  (text: word match)");
        System.out.println("term  category 'outerwear'   -> " + Common.count(es, name, "{\"term\":{\"category\":\"outerwear\"}}") + "  (keyword: exact)");
        System.out.println("term  category 'Outerwear'   -> " + Common.count(es, name, "{\"term\":{\"category\":\"Outerwear\"}}") + "  (keyword is case-sensitive!)");
        System.out.println("term  name.keyword 'Rain'    -> " + Common.count(es, name, "{\"term\":{\"name.keyword\":\"Rain\"}}") + "  (exact value is 'Rain Jacket')");
        System.out.println("term  name.keyword 'Rain Jacket' -> " + Common.count(es, name, "{\"term\":{\"name.keyword\":\"Rain Jacket\"}}"));
        Common.expectError("match on a field with index:false", "such a field is only returned, never searched",
                () -> Common.count(es, name, "{\"match\":{\"internalNote\":\"supplier\"}}"));

        Common.expectError("Wrong type refused (document_parsing_exception)", "send a number, not 'cheap'",
                () -> es.index(i -> i.index(name).id("2").document(JsonData.fromJson("{\"name\":\"Bad\",\"priceMinor\":\"cheap\"}"))));

        // adding a field later is allowed ...
        es.indices().putMapping(m -> m.index(name).withJson(new StringReader("{\"properties\":{\"color\":{\"type\":\"keyword\"}}}")));
        System.out.println("\nAdded field 'color' to the live index: OK");
        // ... changing an existing field's type is NOT
        Common.expectError("Changing a type is refused", "make a NEW index with the right mapping and reindex into it (lessons 5 and 9)",
                () -> es.indices().putMapping(m -> m.index(name).withJson(new StringReader("{\"properties\":{\"priceMinor\":{\"type\":\"keyword\"}}}"))));

        es.indices().delete(d -> d.index(name));
    }
}
