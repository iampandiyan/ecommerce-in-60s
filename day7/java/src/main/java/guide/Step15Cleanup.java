package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import java.util.List;

/**
 * Cleanup: delete every index this guide created (names starting with guide_). Nothing else is touched.
 * Run:   mvn -q compile exec:java "-Dexec.mainClass=guide.Step15Cleanup"
 */
public class Step15Cleanup {
    public static void main(String[] args) throws Exception {
        Common.run(Step15Cleanup::lesson);
    }

    static void lesson(ElasticsearchClient es) throws Exception {
        List<String> names = es.cat().indices().indices().stream().map(i -> i.index()).filter(n -> n != null && n.startsWith(Common.PREFIX)).toList();
        for (String name : names) {
            es.indices().delete(d -> d.index(name));
        }
        System.out.println("deleted: " + (names.isEmpty() ? "nothing to delete" : names));
    }
}
