from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

Role = Literal["system", "user", "assistant"]

class Message(BaseModel):
    role: Role
    content: str

class ChatRequest(BaseModel):
    messages: List[Message]
    top_k: int = 10
    max_hops: int = 2

class Citation(BaseModel):
    node_id: int
    labels: List[str]
    properties: Dict[str, Any]

class RichItem(BaseModel):
    type: Literal["image", "link"]
    url: str
    title: Optional[str] = None

class ChatResponse(BaseModel):
    answer: str
    citations: List[Citation] = []
    items: List[RichItem] = []

class IngestMettaRequest(BaseModel):
    facts: List[str] = Field(default_factory=list)  # e.g., ["(rel PCI_Compliance relates_to Encryption)"]
    text: Optional[str] = None                      # raw MeTTa text to append

class EvalRequest(BaseModel):
    code: str                                       # MeTTa/Minimal MeTTa program
    bare_minimal: bool = True                       # add !(pragma! interpreter bare-minimal)
    type: str
    end_key: str
    properties: Dict[str, Any] = Field(default_factory=dict)

class IngestRequest(BaseModel):
    nodes: List[UpsertNode] = Field(default_factory=list)
    relationships: List[UpsertRel] = Field(default_factory=list)
