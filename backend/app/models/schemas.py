from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


LeadTier = Literal["Hot", "Warm", "Cold"]
LeadStatus = Literal["New", "Contacted", "Qualified", "Demo Booked", "Closed", "Lost"]
SentimentLabel = Literal["positive", "neutral", "negative"]
UserRole = Literal["admin", "rep", "viewer"]


class UserCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: str = Field(..., min_length=3, max_length=200)
    password: str = Field(..., min_length=6, max_length=128)
    role: UserRole = "rep"


class UserLogin(BaseModel):
    email: str
    password: str


class UserPublic(BaseModel):
    id: str
    name: str
    email: str
    role: UserRole
    created_at: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


class LeadProfile(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    budget_inr: Optional[int] = Field(default=None, ge=0)
    timeline: Optional[str] = None
    requirements: Optional[str] = None
    interest_level: Optional[Literal["high", "medium", "low"]] = None


class ScoreBreakdown(BaseModel):
    budget_points: int = 0
    timeline_points: int = 0
    requirements_points: int = 0
    intent_points: int = 0
    reasons: List[str] = Field(default_factory=list)


class LeadRecord(BaseModel):
    id: str
    name: str = "Anonymous Prospect"
    email: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    budget_inr: Optional[int] = None
    timeline: Optional[str] = None
    requirements: Optional[str] = None
    interest_level: Literal["high", "medium", "low"] = "medium"
    score: int = 20
    tier: LeadTier = "Cold"
    status: LeadStatus = "New"
    score_breakdown: ScoreBreakdown = Field(default_factory=ScoreBreakdown)
    memory_notes: List[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)


class LeadUpdateRequest(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    budget_inr: Optional[int] = Field(default=None, ge=0)
    timeline: Optional[str] = None
    requirements: Optional[str] = None
    status: Optional[LeadStatus] = None
    interest_level: Optional[Literal["high", "medium", "low"]] = None


class ChatMessage(BaseModel):
    id: str
    role: Literal["customer", "agent", "system"]
    text: str
    timestamp: str = Field(default_factory=utc_now_iso)
    language: str = "en-IN"
    tools_used: List[str] = Field(default_factory=list)


class CallRecord(BaseModel):
    call_id: str
    lead_id: str
    language: str = "en-IN"
    status: Literal["active", "completed"] = "active"
    consent_given: bool = True
    started_at: str = Field(default_factory=utc_now_iso)
    ended_at: Optional[str] = None
    duration_sec: int = 0
    transcript: List[ChatMessage] = Field(default_factory=list)
    sentiment: SentimentLabel = "neutral"
    sentiment_score: float = 0.0
    summary: Optional[str] = None
    next_action: Optional[str] = None
    key_faqs: List[str] = Field(default_factory=list)
    lead_score_snapshot: int = 0
    lead_tier_snapshot: LeadTier = "Cold"


class AppointmentSlot(BaseModel):
    slot_id: str
    date: str
    start_time: str
    end_time: str
    iso_start: str
    iso_end: str
    available: bool = True


class AppointmentBookRequest(BaseModel):
    lead_id: str
    call_id: Optional[str] = None
    slot_id: str
    customer_name: str = Field(..., min_length=1, max_length=120)
    customer_email: str = Field(..., min_length=3, max_length=200)
    topic: str = "CloudStock Pro Product Demo"
    confirmed: bool = True


class AppointmentRecord(BaseModel):
    id: str
    lead_id: str
    call_id: Optional[str] = None
    customer_name: str
    customer_email: str
    slot_id: str
    date: str
    start_time: str
    end_time: str
    iso_start: str
    iso_end: str
    topic: str
    status: Literal["confirmed", "cancelled"] = "confirmed"
    calendar_provider: Literal["local", "google_calendar"] = "local"
    external_event_id: Optional[str] = None
    created_at: str = Field(default_factory=utc_now_iso)


class KnowledgeDocument(BaseModel):
    doc_id: str
    filename: str
    size_bytes: int
    chunk_count: int
    uploaded_by: str = "admin"
    uploaded_at: str = Field(default_factory=utc_now_iso)
    preview: str = ""


class KnowledgeSearchHit(BaseModel):
    chunk_id: str
    doc_id: str
    filename: str
    page: int
    score: float
    content: str


class EmailNotification(BaseModel):
    id: str
    to_email: str
    subject: str
    body: str
    kind: Literal["appointment_confirmation", "hot_lead_alert", "follow_up"]
    status: Literal["sent", "simulated"] = "simulated"
    created_at: str = Field(default_factory=utc_now_iso)


class AgentSettings(BaseModel):
    agent_name: str = "Aarav"
    company_name: str = "CloudStock Pro"
    product_summary: str = (
        "B2B inventory, multi-warehouse stock tracking, GST billing, and demand forecasting SaaS"
    )
    tone: Literal["consultative", "friendly", "executive"] = "consultative"
    greeting: str = (
        "Hello! I'm Aarav, the AI Sales Advisor at CloudStock Pro. "
        "Please note this conversation is assisted by AI. How can I help your business today?"
    )
    default_language: str = "en-IN"
    voice_rate: float = Field(default=1.0, ge=0.6, le=1.5)
    voice_pitch: float = Field(default=1.0, ge=0.7, le=1.4)
    system_instructions: str = (
        "Be concise, natural for spoken voice (2-3 sentences per turn), ask one focused "
        "qualification question at a time (requirements, budget, timeline, contact details), "
        "ground product answers strictly in retrieved company knowledge, and always request "
        "explicit confirmation before booking an appointment."
    )
    business_hours_start: int = Field(default=10, ge=6, le=16)
    business_hours_end: int = Field(default=18, ge=12, le=22)
    slot_duration_min: int = Field(default=30, ge=15, le=90)
    updated_at: str = Field(default_factory=utc_now_iso)


class AnalyticsOverview(BaseModel):
    total_calls: int
    completed_calls: int
    total_leads: int
    qualified_leads: int
    hot_leads: int
    warm_leads: int
    cold_leads: int
    booked_appointments: int
    conversion_rate: float
    avg_lead_score: float
    avg_call_duration_sec: float
    sentiment_breakdown: Dict[str, int]
    top_faqs: List[Dict[str, Any]]
