from pydantic import BaseModel
from typing import Optional, List, Any, Dict
from datetime import datetime


# ── Agent chat ───────────────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    role: str  # "user" | "assistant"
    content: str


class ChatRequest(BaseModel):
    message: str
    context: Optional[str] = None
    prospect_id: Optional[str] = None
    history: Optional[List[ChatMessage]] = None  # prior turns for multi-turn context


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


# ── Prospects ─────────────────────────────────────────────────────────────────

class ProspectRequest(BaseModel):
    external_id: str
    source: str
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
    score: int = 50


class InteractionRequest(BaseModel):
    channel: str
    direction: str
    content: str
    source: str
    sequence_name: Optional[str] = None
    sequence_step: Optional[int] = None


class InteractionResponse(BaseModel):
    id: int
    prospect_id: str
    channel: str
    direction: str
    content: str
    source: str
    sequence_name: Optional[str]
    sequence_step: Optional[int]
    reply_intent: Optional[str]
    reply_summary: Optional[str]
    created_at: datetime


# ── Outreach generation ───────────────────────────────────────────────────────

class OutreachRequest(BaseModel):
    prospect_external_id: str
    channel: str           # "linkedin" | "email"
    objective: str         # "first_touch" | "follow_up" | "reply" | "nurture"
    agent: Optional[str] = "stan"
    max_chars: Optional[int] = None
    tone: Optional[str] = None
    reply_to: Optional[str] = None
    sequence_name: Optional[str] = None
    sequence_step: Optional[int] = None


class OutreachResponse(BaseModel):
    copy: str
    subject: Optional[str] = None
    agent_used: str
    prospect_external_id: str
    quality_score: Optional[int] = None


class BatchOutreachRequest(BaseModel):
    requests: List[OutreachRequest]


class BatchOutreachResponse(BaseModel):
    results: List[OutreachResponse]
    succeeded: int
    failed: int


# ── Webhooks & classification ─────────────────────────────────────────────────

class WebhookInteractionRequest(BaseModel):
    """Payload SSE or Signal POSTs when an interaction occurs."""
    source: str                          # "sse" | "signal"
    prospect_external_id: str
    channel: str                         # "linkedin" | "email"
    direction: str                       # "outbound" | "inbound"
    content: str
    sequence_name: Optional[str] = None
    sequence_step: Optional[int] = None
    # Prospect fields — upserted if prospect doesn't exist yet
    prospect_name: Optional[str] = None
    prospect_company: Optional[str] = None
    prospect_title: Optional[str] = None
    prospect_email: Optional[str] = None
    prospect_linkedin_url: Optional[str] = None


class ClassificationResult(BaseModel):
    intent: str       # interested|objection|unsubscribe|question|out_of_office|other
    confidence: float
    summary: str


class WebhookResponse(BaseModel):
    interaction_id: int
    classification: Optional[ClassificationResult] = None
    suggested_next_step: Optional[str] = None


class ClassifyRequest(BaseModel):
    content: str
    prospect_external_id: Optional[str] = None
    context: Optional[str] = None


class ClassifyResponse(BaseModel):
    classification: ClassificationResult
    prospect_external_id: Optional[str]
