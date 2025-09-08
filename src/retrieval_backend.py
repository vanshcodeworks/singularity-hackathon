import os
from typing import Any, Dict, List, Tuple

KB_BACKEND = os.getenv("KB_BACKEND", "metta").lower()

def retrieve_context(user_query: str, top_k: int = 5, max_hops: int = 2) -> Tuple[str, List[Dict[str, Any]]]:
    if KB_BACKEND == "metta":
        from .metta_kb import get_metta_kb
        return get_metta_kb().retrieve_context(user_query, top_k=top_k, max_hops=max_hops)

    if KB_BACKEND == "neo4j":
        from .retrieval import retrieve_context as neo_retrieve  # existing implementation
        return neo_retrieve(user_query, top_k=top_k, max_hops=max_hops)

    # hybrid: union contexts favoring MeTTa
    from .metta_kb import get_metta_kb
    from .retrieval import retrieve_context as neo_retrieve
    metta_ctx, metta_cites = get_metta_kb().retrieve_context(user_query, top_k=max(top_k, 10), max_hops=max_hops)
    neo_ctx, neo_cites = neo_retrieve(user_query, top_k=top_k, max_hops=max_hops)
    ctx_parts = []
    if metta_ctx:
        ctx_parts.append("MeTTa Context:\n" + metta_ctx)
    if neo_ctx:
        ctx_parts.append("Neo4j Context:\n" + neo_ctx)
    merged_ctx = "\n\n".join(ctx_parts) if ctx_parts else "No context found."
    # Deduplicate citations by node_id
    seen = set()
    merged = []
    for c in metta_cites + neo_cites:
        nid = c.get("node_id")
        if nid in seen:
            continue
        seen.add(nid)
        merged.append(c)
    return merged_ctx, merged
