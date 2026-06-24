from pydantic import BaseModel
from typing import Optional, List, Any, Dict
from datetime import datetime


# ── Agent chat ──────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    context: Optional[str] = None
    prospect_id: Optional[str] = None  # tie this chat to a prospect


class ChatResponse(BaseModel):
    response: str
    agent_name: str
    conversation_id: int


class NoteRequest(BaseModel):
    content: str
    metadata: Optional[Dict[str, Any]] = None


class NoteResponse(BaseModel):
    id: int
    content: str
    agent_name: str
    created_at: datetime


class SearchResult(BaseModel):
    content: str
    score: float
    source: str
    created_at: Optional[datetime] = None


class SearchResponse(BaseModel):
    results: List[SearchResult]
    query: str
    agent_name: str


# ── Prospects ────────────────────────────────────────────────────────────────

class ProspectRequest(BaseModel):
    external_id: str
    source: str  # "sse" | "signal" | "manual"
    name: str
    company: Optional[str] = None
    title: Optional[str] = None
    email: Optional[str] = None
    linkedin_url: Optional[str] = None
    extra: Optional[Dict[str, Any]] = None


class ProspectResponse(BaseModel):
    id: int
    external_id: str
    source: str
    name: str
    company: Optional[str]
    title: Optional[str]
    email: Optional[str]
    linkedin_url: Optional[str]
    created_at: datetime


class InteractionRequest(BaseModel):
    channel: str  # "linkedin" | "email"
    direction: str  # "outbound" | "inbound"
    content: str
    source: str  # "sse" | "signal" | "manual"


class InteractionResponse(BaseModel):
    id: int
    prospect_id: str
    channel: str
    direction: str
    content: str
    source: str
    created_at: datetime


# ── Outreach generation (SSE / Signal integration) ──────────────────────────

class OutreachRequest(BaseModel):
    prospect_external_id: str
    channel: str  # "linkedin" | "email"
    objective: str  # "first_touch" | "follow_up" | "reply" | "nurture"
    agent: Optional[str] = "stan"  # which agent generates the copy
    max_chars: Optional[int] = None
    tone: Optional[str] = None  # "professional" | "casual" | "direct"
    reply_to: Optional[str] = None  # content of the message being replied to


class OutreachResponse(BaseModel):
    copy: str
    subject: Optional[str] = None  # populated for email channel
    agent_used: str
    prospect_external_id: str
