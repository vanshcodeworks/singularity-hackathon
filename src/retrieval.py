from typing import Any, Dict, List, Tuple
from . import kg

def format_context(nodes: List[Dict[str, Any]], rels: List[Dict[str, Any]]) -> Tuple[str, List[Dict[str, Any]]]:
    def safe_prop(d, k):
        v = d.get(k)
        return v if isinstance(v, (str, int, float)) else None

    node_lines = []
    for n in nodes:
        nid = n["id"]
        labels = ":".join(n.get("labels", []))
        props = n.get("props", {})
        name = safe_prop(props, "name") or safe_prop(props, "title") or safe_prop(props, "question") or props.get("key")
        desc = safe_prop(props, "description") or safe_prop(props, "answer") or safe_prop(props, "text")
        url = safe_prop(props, "url")
        line = f"- [{nid}] {labels} :: {name or 'N/A'}"
        if desc:
            line += f" — {str(desc)[:240]}"
        if url:
            line += f" (url: {url})"
        node_lines.append(line)

    rel_lines = [f"- ({r['start']})-[:{r['type']}]->({r['end']})" for r in rels]

    context = []
    if node_lines:
        context.append("Nodes:")
        context.extend(node_lines)
    if rel_lines:
        context.append("Relationships:")
        context.extend(rel_lines)

    citations = [
        {
            "node_id": n["id"],
            "labels": n.get("labels", []),
            "properties": n.get("props", {}),
        }
        for n in nodes
    ]
    return "\n".join(context), citations

def retrieve_context(user_query: str, top_k: int = 5, max_hops: int = 2):
    nodes, rels = kg.search_and_expand(user_query, top_k=top_k, max_hops=max_hops)
    return format_context(nodes, rels)
