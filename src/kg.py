import os
import re
import hashlib
from typing import Any, Dict, List, Optional, Set, Tuple
from dotenv import load_dotenv

load_dotenv()

# MeTTa (Hyperon) is optional; code falls back to text-only parsing if not available.
try:
    from hyperon import MeTTa  # type: ignore
except Exception:
    MeTTa = None

METTA_KB_PATH = os.getenv("METTA_KB_PATH", "kb/core.metta")
METTA_USER_KB_PATH = os.getenv("METTA_USER_KB_PATH", "kb/user.metta")

# (rel Subject Predicate Object)
_TRIPLE_RE = re.compile(r"\(\s*rel\s+([^\s()]+)\s+([^\s()]+)\s+([^\s()]+)\s*\)", re.IGNORECASE)

def _stable_id(s: str) -> int:
    return int(hashlib.md5(s.encode("utf-8")).hexdigest()[:8], 16)

def _tok(v: Any) -> str:
    # Turn Python values into single-token MeTTa-friendly strings
    if v is None:
        return "None"
    if isinstance(v, (int, float)):
        return str(v)
    s = str(v).strip()
    if not s:
        return "Empty"
    # spaces -> underscore, keep URL-safe characters
    s = re.sub(r"\s+", "_", s)
    s = re.sub(r"[^A-Za-z0-9_\-.:/]", "_", s)
    return s

class _MettaStore:
    def __init__(self, kb_path: str, user_path: Optional[str] = None):
        self.kb_path = kb_path
        self.user_path = user_path
        self.engine = MeTTa() if MeTTa else None
        self._facts: List[Tuple[str, str, str]] = []  # (S, P, O)
        self._load_files()

    def _read_all(self) -> str:
        buf = ""
        for path in [self.kb_path, self.user_path]:
            if path and os.path.isfile(path):
                with open(path, "r", encoding="utf-8") as f:
                    buf += f.read() + "\n"
        return buf

    def _load_files(self):
        contents = self._read_all()
        if self.engine and contents.strip():
            try:
                self.engine.run(contents)
            except Exception:
                pass
        self._facts = []
        for line in contents.splitlines():
            m = _TRIPLE_RE.search(line)
            if m:
                s, p, o = m.groups()
                self._facts.append((s, p, o))

    def add_facts(self, text: str) -> int:
        text = (text or "").strip()
        if not text:
            return 0
        if self.user_path:
            os.makedirs(os.path.dirname(self.user_path), exist_ok=True)
            with open(self.user_path, "a", encoding="utf-8") as f:
                f.write(text + ("\n" if not text.endswith("\n") else ""))
        if self.engine:
            try:
                self.engine.run(text)
            except Exception:
                pass
        added = 0
        for line in text.splitlines():
            m = _TRIPLE_RE.search(line)
            if m:
                s, p, o = m.groups()
                self._facts.append((s, p, o))
                added += 1
        return added

    def eval(self, code: str, bare_minimal: bool = True) -> List[str]:
        if not self.engine:
            return ["MeTTa engine not available"]
        src = ("!(pragma! interpreter bare-minimal)\n" + code) if bare_minimal else code
        try:
            res = self.engine.run(src) or []
            return [str(x) for x in res]
        except Exception as e:
            return [f"Error: {e}"]

    # --- Graph helpers ---
    def _match(self, q: str) -> List[Tuple[str, str, str]]:
        q = (q or "").lower().strip()
        if not q:
            return []
        out: List[Tuple[str, str, str]] = []
        for s, p, o in self._facts:
            if q in s.lower() or q in p.lower() or q in o.lower():
                out.append((s, p, o))
        return out

    def _expand(self, seeds: List[Tuple[str, str, str]], max_hops: int = 2) -> List[Tuple[str, str, str]]:
        if not seeds:
            return []
        edges = set(self._facts)
        adj: Dict[str, Set[Tuple[str, str, str]]] = {}
        def add(ent: str, t: Tuple[str, str, str]): adj.setdefault(ent, set()).add(t)
        for s, p, o in edges:
            add(s, (s, p, o))
            add(o, (s, p, o))
        q: List[Tuple[str, int]] = []
        seen: Set[str] = set()
        for s, _, o in seeds:
            for e in (s, o):
                if e not in seen:
                    seen.add(e); q.append((e, 0))
        sel: Set[Tuple[str, str, str]] = set(seeds)
        while q:
            ent, d = q.pop(0)
            if d >= max_hops: continue
            for t in adj.get(ent, []):
                sel.add(t)
                s2, _, o2 = t
                for nxt in (s2, o2):
                    if nxt not in seen:
                        seen.add(nxt); q.append((nxt, d + 1))
        return list(sel)

# Singleton store
_store: Optional[_MettaStore] = None
def _get_store() -> _MettaStore:
    global _store
    if _store is None:
        _store = _MettaStore(METTA_KB_PATH, METTA_USER_KB_PATH)
    return _store

# --- Compatibility layer with previous Neo4j-based API ---

def run_cypher(query: str, params: Dict[str, Any] | None = None) -> List[Dict[str, Any]]:
    # Neo4j removed; expose explicit error to callers that still attempt to use it.
    raise NotImplementedError("Neo4j support removed. Use MeTTa eval/add_facts or search_and_expand.")

def upsert_nodes(nodes: List[Dict[str, Any]]) -> List[int]:
    """
    Convert nodes into MeTTa facts:
      - labels: (rel <key> label <Label>)
      - properties: (rel <key> prop_<k> <vToken>)
      - name/title/description/url get special 'prop_' as well; 'name' also set via (prop_name)
    Returns stable IDs for keys.
    """
    if not nodes:
        return []
    facts: List[str] = []
    ids: List[int] = []
    for n in nodes:
        key = _tok(n.get("key") or n.get("properties", {}).get("key") or "")
        if not key:
            continue
        ids.append(_stable_id(key))
        labels = n.get("labels") or []
        props = n.get("properties") or {}
        for l in labels:
            facts.append(f"(rel {key} label {_tok(l)})")
        for k, v in props.items():
            facts.append(f"(rel {key} prop_{_tok(k)} {_tok(v)})")
        # Ensure a display name if missing
        if "name" in props:
            facts.append(f"(rel {key} name {_tok(props['name'])})")
    _get_store().add_facts("\n".join(facts))
    return ids

def upsert_relationships(rels: List[Dict[str, Any]]) -> int:
    """
    Convert relationships into MeTTa facts:
      (rel <start_key> <TYPE> <end_key>)
    """
    if not rels:
        return 0
    facts: List[str] = []
    for r in rels:
        s = _tok(r.get("start_key"))
        t = _tok(r.get("end_key"))
        typ = _tok(r.get("type"))
        if not (s and t and typ):
            continue
        facts.append(f"(rel {s} {typ} {t})")
    return _get_store().add_facts("\n".join(facts))

def search_and_expand(query: str, top_k: int = 5, max_hops: int = 2) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """
    Returns:
      nodes: [{id, labels, props}]
      rels:  [{id, type, start, end, props}]
    labels default to ["Entity"]; props derive from prop_* and name facts.
    """
    store = _get_store()
    seeds = store._match(query)[:top_k]
    triples = store._expand(seeds, max_hops=max_hops) if seeds else []

    # Build node attributes
    props_map: Dict[str, Dict[str, Any]] = {}
    labels_map: Dict[str, Set[str]] = {}

    for s, p, o in store._facts:
        if p.lower() == "label":
            labels_map.setdefault(s, set()).add(o)
        elif p.startswith("prop_") or p in {"name", "description", "url"}:
            key = p if p.startswith("prop_") else f"prop_{p}"
            props_map.setdefault(s, {})
            # Drop "prop_" prefix when projecting out
            clean_k = key[5:]
            props_map[s][clean_k] = o

    # Collect nodes involved in expanded triples
    entities: Set[str] = set()
    for s, _, o in triples:
        entities.add(s); entities.add(o)

    nodes: List[Dict[str, Any]] = []
    for ent in sorted(entities):
        nid = _stable_id(ent)
        labels = ["Entity"] + sorted(list(labels_map.get(ent, [])))
        p = props_map.get(ent, {})
        if "name" not in p:
            p["name"] = ent
        nodes.append({"id": nid, "labels": labels, "props": p})

    # Relationships (ignore label/prop_* predicates)
    rels: List[Dict[str, Any]] = []
    for s, p, o in triples:
        if p.lower() == "label" or p.startswith("prop_"):
            continue
        rels.append({
            "id": _stable_id(f"{s}|{p}|{o}"),
            "type": p,
            "start": _stable_id(s),
            "end": _stable_id(o),
            "props": {}
        })

    return nodes, rels
