import os
from typing import List, Dict
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from dotenv import load_dotenv

from src.schemas import ChatRequest, ChatResponse, Citation, IngestMettaRequest, EvalRequest
from src.metta_kb import get_metta_kb
from src.llm import chat_complete

load_dotenv()
app = FastAPI(title="Domain FAQ + MeTTa (Minimal MeTTa)")

@app.get("/health")
def health():
    try:
        _ = get_metta_kb()
        return {"status": "ok", "backend": "metta"}
    except Exception as e:
        return JSONResponse(status_code=500, content={"status": "error", "detail": str(e)})

@app.post("/ingest/metta")
def ingest_metta(req: IngestMettaRequest):
    kb = get_metta_kb()
    payload = ""
    if req.facts:
        payload += "\n".join(req.facts) + "\n"
    if req.text:
        payload += req.text.strip() + ("\n" if not req.text.endswith("\n") else "")
    added = kb.add_facts(payload)
    return {"facts_added": added}

@app.post("/metta/eval")
def metta_eval(req: EvalRequest):
    kb = get_metta_kb()
    results = kb.eval(req.code, bare_minimal=req.bare_minimal)
    return {"results": results}

@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest):
    user_query = next((m.content for m in reversed(req.messages) if m.role == "user"), "")
    context, citations_raw = get_metta_kb().retrieve_context(user_query, top_k=req.top_k, max_hops=req.max_hops)

    preface = "You are a domain-specific assistant. Answer using ONLY the graph context. If missing info, say so."
    final_system = f"{preface}\n\nGraph Context:\n{context}\n\nRules:\n- Cite node IDs you used.\n- Be concise and structured."
    messages = [{"role": m.role, "content": m.content} for m in req.messages]

    answer = chat_complete(messages, system_prompt=final_system)
    citations: List[Citation] = [
        Citation(node_id=c["node_id"], labels=c["labels"], properties=c["properties"]) for c in citations_raw
    ]
    items = []
    return ChatResponse(answer=answer, citations=citations, items=items)
    user_query = next((m.content for m in reversed(req.messages) if m.role == "user"), "")
    context, citations_raw = retrieve_context(user_query, top_k=req.top_k, max_hops=req.max_hops)

    system_prompt = os.getenv("SYSTEM_PROMPT", "")
    preface = "You are a domain-specific assistant. Answer using ONLY the graph context. If missing info, say so."
    final_system = f"{preface}\n\nGraph Context:\n{context}\n\nRules:\n- Cite node IDs you used.\n- Be concise and structured."
    messages = [{"role": m.role, "content": m.content} for m in req.messages]

    answer = chat_complete(messages, system_prompt=final_system)
    citations: List[Citation] = [
        Citation(node_id=c["node_id"], labels=c["labels"], properties=c["properties"]) for c in citations_raw
    ]
    # Basic multi-format example: add links from node properties if present
    items = []
    for c in citations_raw:
        url = c["properties"].get("url")
        title = c["properties"].get("name") or c["properties"].get("title")
        if url:
            items.append({"type": "link", "url": url, "title": title})

    return ChatResponse(answer=answer, citations=citations, items=[])
