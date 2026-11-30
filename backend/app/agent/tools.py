from typing import Any, Dict, List, Optional

from app.db.repository import repository
from app.models.schemas import (
    AppointmentBookRequest,
    LeadProfile,
    LeadRecord,
)
from app.rag.vector_store import vector_store
from app.services.analytics_service import analyse_text_sentiment, finalize_call_analytics
from app.services.calendar_service import book_appointment, get_available_slots
from app.services.email_service import send_hot_lead_alert
from app.services.lead_scorer import calculate_lead_score


def tool_search_knowledge(query: str, top_k: int = 3) -> List[Dict[str, Any]]:
    hits = vector_store.query(query, top_k=top_k)
    return [h.model_dump() for h in hits]


def tool_analyse_sentiment(text: str) -> Dict[str, Any]:
    label, score = analyse_text_sentiment(text)
    return {"sentiment": label, "sentiment_score": score}


def tool_calculate_lead_score(
    profile_data: Dict[str, Any], sentiment_score: float = 0.0, message_count: int = 0
) -> Dict[str, Any]:
    profile = LeadProfile(**profile_data)
    score, tier, breakdown = calculate_lead_score(profile, sentiment_score, message_count)
    return {"score": score, "tier": tier, "breakdown": breakdown.model_dump()}


async def tool_save_customer(
    lead_id: str,
    profile_data: Dict[str, Any],
    sentiment_score: float = 0.0,
    message_count: int = 0,
) -> LeadRecord:
    profile = LeadProfile(**profile_data)
    existing = await repository.get_lead(lead_id)
    score, tier, breakdown = calculate_lead_score(profile, sentiment_score, message_count)

    was_hot = existing.tier == "Hot" if existing else False

    if existing is None:
        lead = LeadRecord(
            id=lead_id,
            name=profile.name or "Anonymous Prospect",
            email=profile.email,
            phone=profile.phone,
            company=profile.company,
            budget_inr=profile.budget_inr,
            timeline=profile.timeline,
            requirements=profile.requirements,
            interest_level=profile.interest_level or "medium",
            score=score,
            tier=tier,
            status="Qualified" if score >= 55 else "Contacted",
            score_breakdown=breakdown,
        )
    else:
        lead = existing
        if profile.name:
            lead.name = profile.name
        if profile.email:
            lead.email = profile.email
        if profile.phone:
            lead.phone = profile.phone
        if profile.company:
            lead.company = profile.company
        if profile.budget_inr is not None:
            lead.budget_inr = profile.budget_inr
        if profile.timeline:
            lead.timeline = profile.timeline
        if profile.requirements:
            lead.requirements = profile.requirements
        if profile.interest_level:
            lead.interest_level = profile.interest_level
        lead.score = score
        lead.tier = tier
        lead.score_breakdown = breakdown
        if lead.status in ("New", "Contacted") and score >= 55:
            lead.status = "Qualified"

    saved = await repository.upsert_lead(lead)
    if tier == "Hot" and not was_hot:
        await send_hot_lead_alert(saved)
    return saved


async def tool_check_availability(limit: int = 4) -> List[Dict[str, Any]]:
    slots = await get_available_slots(days_ahead=5)
    available = [s.model_dump() for s in slots if s.available]
    return available[:limit]


async def tool_book_appointment(
    lead_id: str,
    call_id: Optional[str],
    slot_id: str,
    customer_name: str,
    customer_email: str,
    topic: str = "CloudStock Pro Product Demo",
    confirmed: bool = False,
) -> Dict[str, Any]:
    req = AppointmentBookRequest(
        lead_id=lead_id,
        call_id=call_id,
        slot_id=slot_id,
        customer_name=customer_name,
        customer_email=customer_email,
        topic=topic,
        confirmed=confirmed,
    )
    appt = await book_appointment(req)
    return appt.model_dump()


async def tool_generate_summary(call_id: str) -> None:
    await finalize_call_analytics(call_id)
