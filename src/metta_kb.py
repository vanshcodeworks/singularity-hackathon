import os
import re
import hashlib
from typing import Any, Dict, List, Optional, Set, Tuple
from dotenv import load_dotenv

load_dotenv()

try:
    from hyperon import MeTTa  # type: ignore
except Exception:
    MeTTa = None

METTA_KB_PATH = os.getenv("METTA_KB_PATH", "kb/core.metta")
METTA_USER_KB_PATH = os.getenv("METTA_USER_KB_PATH", "kb/user.metta")

_TRIPLE_RE = re.compile(r"\(\s*rel\s+([^\s()]+)\s+([^\s()]+)\s+([^\s()]+)\s*\)", re.IGNORECASE)

def _stable_id(s: str) -> int:
    return int(hashlib.md5(s.encode("utf-8")).hexdigest()[:8], 16)

class MettaKB:
    def __init__(self, kb_path: str, user_path: Optional[str] = None):
        self.kb_path = kb_path
        self.user_path = user_path
        self.engine = MeTTa() if MeTTa else None
        self._facts: List[Tuple[str, str, str]] = []  # (S, P, O)
        self._load_files()

    def _load_files(self):
        contents = ""
        for path in [self.kb_path, self.user_path]:
            if path and os.path.isfile(path):
                with open(path, "r", encoding="utf-8") as f:
                    contents += f.read() + "\n"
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
        code = (code or "").strip()
        if not code:
            return []
        if not self.engine:
            return ["MeTTa engine not available"]
        src = ("!(pragma! interpreter bare-minimal)\n" + code) if bare_minimal else code
        try:
            res = self.engine.run(src) or []
            # Convert atoms to strings
            return [str(x) for x in res]
        except Exception as e:
            return [f"Error: {e}"]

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

    def retrieve_context(self, user_query: str, top_k: int = 10, max_hops: int = 2) -> Tuple[str, List[Dict[str, Any]]]:
        seeds = self._match(user_query)[:top_k]
        triples = self._expand(seeds, max_hops=max_hops) if seeds else []
        entities: Dict[str, Dict[str, Any]] = {}
        for s, _, o in triples:
            for ent in (s, o):
                if ent not in entities:
                    entities[ent] = {"id": _stable_id(ent), "labels": ["Entity"], "props": {"name": ent}}
        node_lines = [f"- [{n['id']}] Entity :: {n['props']['name']}" for n in entities.values()]
        rel_lines = [f"- ({_stable_id(s)})-[:{p}]->({_stable_id(o)})" for s, p, o in triples]
        parts: List[str] = []
        if node_lines: parts += ["Nodes:", *node_lines]
        if rel_lines: parts += ["Relationships:", *rel_lines]
        citations = [{"node_id": n["id"], "labels": n["labels"], "properties": n["props"]} for n in entities.values()]
        return ("\n".join(parts) if parts else "No matching MeTTa facts found."), citations

_singleton: Optional[MettaKB] = None
def get_metta_kb() -> MettaKB:
    global _singleton
    if _singleton is None:
        _singleton = MettaKB(METTA_KB_PATH, METTA_USER_KB_PATH)
    return _singleton
        ]
        return ("\n".join(context_parts) if context_parts else "No matching MeTTa facts found."), citations

# Singleton accessor
_metta_singleton: Optional[MettaKB] = None

def get_metta_kb() -> MettaKB:
    global _metta_singleton
    if _metta_singleton is None:
        _metta_singleton = MettaKB(METTA_KB_PATH, METTA_USER_KB_PATH)
    return _metta_singleton
