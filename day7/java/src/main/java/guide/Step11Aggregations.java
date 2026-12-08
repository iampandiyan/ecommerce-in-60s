package guide;

import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.aggregations.Aggregate;
import co.elastic.clients.elasticsearch._types.aggregations.StringTermsBucket;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/**
 * Lesson 11 (Shopper / Analyst): aggregations = counts and numbers over the matching documents. This powers shop "facets".
 *
 * Think GROUP BY. They work on keyword / number / date fields (fields with doc_values), NOT on analyzed text.
 * REST:  POST /guide_products/_search {"size":0, "aggs": {"by_cat": {"terms": {"field":"category"}}}}
 * Run:   mvn -q compile exec:java "-Dexec.mainClass=guide.Step11Aggregations"
 */
public class Step11Aggregations {
    public static void main(String[] args) throws Exception {
        Common.run(Step11Aggregations::lesson);
    }

    static Map<String, Aggregate> agg(ElasticsearchClient es, String body) throws Exception {
        return es.search(s -> s.index(Loader.ALIAS).withJson(new java.io.StringReader(body)), Void.class).aggregations();
    }

    static List<String> terms(Aggregate a) {
        List<String> out = new ArrayList<>();
        for (StringTermsBucket b : a.sterms().buckets().array()) {
            out.add(b.key().stringValue() + "=" + b.docCount());
        }
        return out;
    }

    static void lesson(ElasticsearchClient es) throws Exception {
        Loader.build(es, 20, false);      // a fresh, known index, so your scores match the guide (updates and deletes shift scores slightly)

        // 1. terms: how many products per category / brand
        System.out.println("per category: " + terms(agg(es, "{\"size\":0,\"aggs\":{\"c\":{\"terms\":{\"field\":\"category\"}}}}").get("c")));
        System.out.println("top 5 brands: " + terms(agg(es, "{\"size\":0,\"aggs\":{\"b\":{\"terms\":{\"field\":\"brand.keyword\",\"size\":5}}}}").get("b")));

        // 2. range: price buckets in paise (keyed so the labels are readable)
        var ranges = agg(es, """
                {"size":0,"aggs":{"p":{"range":{"field":"priceMinor","ranges":[
                  {"key":"under Rs 500","to":50000},{"key":"Rs 500-1500","from":50000,"to":150000},{"key":"over Rs 1500","from":150000}]}}}}""").get("p");
        List<String> rb = new ArrayList<>();
        ranges.range().buckets().array().forEach(b -> rb.add(b.key() + "=" + b.docCount()));
        System.out.println("price buckets: " + rb);

        // 3. metrics: min / max / avg / sum in one go
        var st = agg(es, "{\"size\":0,\"aggs\":{\"s\":{\"stats\":{\"field\":\"priceMinor\"}}}}").get("s").stats();
        Common.show("price stats (paise)", "count=" + st.count() + " min=" + st.min() + " max=" + st.max() + " avg=" + st.avg() + " sum=" + st.sum());

        // 4. sub-aggregation: average price INSIDE each category
        var sub = agg(es, "{\"size\":0,\"aggs\":{\"c\":{\"terms\":{\"field\":\"category\"},\"aggs\":{\"avg_price\":{\"avg\":{\"field\":\"priceMinor\"}}}}}}").get("c");
        List<String> avg = new ArrayList<>();
        sub.sterms().buckets().array().forEach(b -> avg.add(b.key().stringValue() + "=" + Math.round(b.aggregations().get("avg_price").avg().value() / 100)));
        System.out.println("avg price per category (rupees): " + avg);

        // 5. the same facets, but only over a search ("rain"): facets always reflect the current query
        System.out.println("categories among 'rain' results: " + terms(agg(es,
                "{\"size\":0,\"query\":{\"multi_match\":{\"query\":\"rain\",\"fields\":[\"name\",\"description\"]}},\"aggs\":{\"c\":{\"terms\":{\"field\":\"category\"}}}}").get("c")));

        // 6. date histogram: products added per month
        var months = agg(es, "{\"size\":0,\"aggs\":{\"m\":{\"date_histogram\":{\"field\":\"createdAt\",\"calendar_interval\":\"month\",\"format\":\"yyyy-MM\"}}}}").get("m");
        List<String> mb = new ArrayList<>();
        months.dateHistogram().buckets().array().forEach(b -> mb.add(b.keyAsString() + "=" + b.docCount()));
        System.out.println("added per month: " + mb);

        // 7. post_filter = multi-select facets (what shops do).
        //    The RESULTS are narrowed to outerwear, but the category facet still shows every category,
        //    so the shopper can tick a second category. The brand facet is scoped to the chosen category.
        var resp = es.search(s -> s.index(Loader.ALIAS).withJson(new java.io.StringReader("""
                {"size":0,"query":{"match_all":{}},"post_filter":{"term":{"category":"outerwear"}},
                 "aggs":{"category":{"terms":{"field":"category"}},
                         "brand_in_selection":{"filter":{"term":{"category":"outerwear"}},"aggs":{"b":{"terms":{"field":"brand.keyword"}}}}}}""")), Void.class);
        System.out.println("\npost_filter hits: " + resp.hits().total().value() + " (only outerwear)");
        System.out.println("category facet still shows all: " + terms(resp.aggregations().get("category")));
        System.out.println("brand facet inside outerwear   : " + terms(resp.aggregations().get("brand_in_selection").filter().aggregations().get("b")));
    }
}
