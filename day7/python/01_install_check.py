"""Lesson 1 (Search Admin): is Elasticsearch up, and what is in it?

REST equivalents:  GET /    GET /_cluster/health    GET /_cat/indices?v
Run:  python 01_install_check.py
"""
from common import ES_URL, client, show

es = client()
info = es.info()
show("Server", {"url": ES_URL, "version": info["version"]["number"], "cluster": info["cluster_name"], "tagline": info["tagline"]})

health = es.cluster.health()
show("Cluster health", {k: health[k] for k in ("status", "number_of_nodes", "active_primary_shards", "unassigned_shards")})
print("green = all good | yellow = a replica has no home (normal on one node when replicas>0) | red = a primary shard is missing")

print("\n=== Indexes you already have (we never touch these)")
print(es.cat.indices(v=True, h="health,index,docs.count,store.size"))
