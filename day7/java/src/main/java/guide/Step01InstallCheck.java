package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch.cluster.HealthResponse;
import co.elastic.clients.elasticsearch.core.InfoResponse;

/**
 * Lesson 1 (Search Admin): is Elasticsearch up, and what is in it?
 * REST equivalents:  GET /    GET /_cluster/health    GET /_cat/indices?v
 * Run:  mvn -q compile exec:java "-Dexec.mainClass=guide.Step01InstallCheck"
 */
public class Step01InstallCheck {
    public static void main(String[] args) throws Exception {
        Common.run(Step01InstallCheck::lesson);
    }

    static void lesson(ElasticsearchClient es) throws Exception {

        InfoResponse info = es.info();
        Common.show("Server", "url=" + Common.ES_URL + " version=" + info.version().number() + " cluster=" + info.clusterName() + " tagline=" + info.tagline());

        HealthResponse health = es.cluster().health();
        Common.show("Cluster health", "status=" + health.status() + " nodes=" + health.numberOfNodes()
                + " activePrimaryShards=" + health.activePrimaryShards() + " unassignedShards=" + health.unassignedShards());
        System.out.println("green = all good | yellow = a replica has no home (normal on one node when replicas>0) | red = a primary shard is missing");

        System.out.println("\n=== Indexes you already have (we never touch these)");
        es.cat().indices().indices().forEach(i -> System.out.printf("  %-6s %-40s docs=%s%n", i.health(), i.index(), i.docsCount()));
    }
}
