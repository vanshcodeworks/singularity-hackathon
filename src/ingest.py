from typing import Dict, List, Tuple
from . import kg

def ingest_batch(nodes: List[Dict], relationships: List[Dict]) -> Tuple[int, int]:
    node_count = 0
    rel_count = 0
    if nodes:
        ids = kg.upsert_nodes(nodes)
        node_count = len(ids)
    if relationships:
        rel_count = kg.upsert_relationships(relationships)
    return node_count, rel_count
