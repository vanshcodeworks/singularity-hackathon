import os
from typing import List, Dict
from dotenv import load_dotenv

load_dotenv()

_SYSTEM_PROMPT = os.getenv("SYSTEM_PROMPT", "Use graph context to answer. Be concise and cite node IDs used.")
_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
_OPENAI_KEY = os.getenv("OPENAI_API_KEY")

def chat_complete(messages: List[Dict[str, str]], system_prompt: str | None = None) -> str:
    sys = system_prompt or _SYSTEM_PROMPT
    if not _OPENAI_KEY:
        # Fallback: echo-based deterministic response for local testing
        user_last = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        return f"(LLM not configured) Context-only answer: {user_last[:200]}"
    try:
        from openai import OpenAI
        client = OpenAI(api_key=_OPENAI_KEY)
        full_messages = [{"role": "system", "content": sys}] + messages
        resp = client.chat.completions.create(model=_MODEL, messages=full_messages, temperature=0.2)
        return (resp.choices[0].message.content or "").strip()
    except Exception as e:
        return f"LLM error: {e}"
