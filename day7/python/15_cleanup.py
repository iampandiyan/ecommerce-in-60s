"""Cleanup: delete every index this guide created (names starting with guide_). Nothing else is touched.
Run:  python 12_cleanup.py
"""
from common import PREFIX, client

es = client()
names = [i["index"] for i in es.cat.indices(format="json", h="index") if i["index"].startswith(PREFIX)]
for name in names:
    es.indices.delete(index=name)
print("deleted:", names or "nothing to delete")
