package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.Refresh;
import co.elastic.clients.json.JsonData;
import java.io.StringReader;

/**
 * Lesson 2 (Search Admin): create an index, settings, and what `dynamic` does.
 *
 * An index is like a table. Its SETTINGS say how it is stored (shards, replicas); its MAPPING says what the fields are.
 * REST:  PUT /guide_demo   {settings, mappings}     DELETE /guide_demo     GET /guide_demo
 * Run:   mvn -q compile exec:java "-Dexec.mainClass=guide.Step02CreateIndex"
 */
public class Step02CreateIndex {
    public static void main(String[] args) throws Exception {
        Common.run(Step02CreateIndex::lesson);
    }

    static void lesson(ElasticsearchClient es) throws Exception {
        String name = Common.guard("guide_demo");
        if (es.indices().exists(e -> e.index(name)).value()) {
            es.indices().delete(d -> d.index(name));
        }

        // 1) The smallest possible index: no mapping at all. Elasticsearch GUESSES field types from the first document.
        es.indices().create(c -> c.index(name).settings(s -> s.numberOfShards("1").numberOfReplicas("0")));
        es.index(i -> i.index(name).id("1").refresh(Refresh.True)
                .document(JsonData.fromJson("{\"name\":\"Rain Jacket\",\"price\":2499,\"tags\":[\"rain\",\"jacket\"]}")));
        Common.show("Guessed mapping (dynamic: true is the default)", es.indices().getMapping(g -> g.index(name)).get(name).mappings());
        System.out.println("Notice: 'name' became text + a .keyword subfield, 'price' became long. Convenient, but a typo like 'pricee' would silently create a new field.");

        // 2) The same index with dynamic: strict. Unknown fields are refused.
        es.indices().delete(d -> d.index(name));
        es.indices().create(c -> c.index(name).withJson(new StringReader("""
                {"settings": {"number_of_shards": 1, "number_of_replicas": 0},
                 "mappings": {"dynamic": "strict", "properties": {"name": {"type": "text"}, "price": {"type": "long"}}}}""")));
        es.index(i -> i.index(name).id("1").refresh(Refresh.True).document(JsonData.fromJson("{\"name\":\"Rain Jacket\",\"price\":2499}")));
        Common.expectError("Strict mapping rejects the typo 'pricee'", "put the field in the mapping first",
                () -> es.index(i -> i.index(name).id("2").document(JsonData.fromJson("{\"name\":\"Poncho\",\"pricee\":499}"))));

        // 3) Creating an index that exists is an error, not a silent overwrite.
        Common.expectError("Create twice", "check exists() first", () -> es.indices().create(c -> c.index(name)));

        Common.show("Settings we chose", "shards=" + es.indices().getSettings(g -> g.index(name)).get(name).settings().index().numberOfShards()
                + " replicas=" + es.indices().getSettings(g -> g.index(name)).get(name).settings().index().numberOfReplicas());
        es.indices().delete(d -> d.index(name));
        System.out.println("\nCleaned up guide_demo.");
    }
}
