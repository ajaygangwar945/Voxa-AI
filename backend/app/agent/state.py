from typing import Any, Dict, List, Optional, TypedDict


class SalesAgentState(TypedDict, total=False):
    call_id: str
    lead_id: str
    language: str
    user_message: str
    history: List[Dict[str, str]]
    extracted_profile: Dict[str, Any]
    lead_score: int
    lead_tier: str
    score_breakdown: Dict[str, Any]
    sentiment: str
    sentiment_score: float
    rag_hits: List[Dict[str, Any]]
    available_slots: List[Dict[str, Any]]
    pending_slot: Optional[Dict[str, Any]]
    booked_appointment: Optional[Dict[str, Any]]
    tools_used: List[str]
    confirmation_required: bool
    reply: str
