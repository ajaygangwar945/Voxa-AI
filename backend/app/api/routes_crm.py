from typing import Optional

from fastapi import APIRouter, HTTPException

from app.db.repository import repository
from app.models.schemas import LeadProfile, LeadUpdateRequest
from app.services.analytics_service import compute_analytics_overview
from app.services.lead_scorer import calculate_lead_score

router = APIRouter(prefix="/api", tags=["CRM & Analytics"])


@router.get("/leads")
async def list_leads(tier: Optional[str] = None, status: Optional[str] = None):
    leads = await repository.list_leads(tier=tier, status=status)
    return {"leads": [l.model_dump() for l in leads]}


@router.get("/leads/{lead_id}")
async def get_lead(lead_id: str):
    lead = await repository.get_lead(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    calls = await repository.list_calls(lead_id=lead_id)
    return {"lead": lead.model_dump(), "calls": [c.model_dump() for c in calls]}


@router.patch("/leads/{lead_id}")
async def update_lead(lead_id: str, req: LeadUpdateRequest):
    lead = await repository.get_lead(lead_id)
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    updates = req.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(lead, k, v)

    profile = LeadProfile(
        name=lead.name,
        email=lead.email,
        phone=lead.phone,
        company=lead.company,
        budget_inr=lead.budget_inr,
        timeline=lead.timeline,
        requirements=lead.requirements,
        interest_level=lead.interest_level,
    )
    score, tier, breakdown = calculate_lead_score(profile)
    lead.score = score
    lead.tier = tier
    lead.score_breakdown = breakdown
    saved = await repository.upsert_lead(lead)
    return {"lead": saved.model_dump()}


@router.get("/calls")
async def list_calls(lead_id: Optional[str] = None):
    calls = await repository.list_calls(lead_id=lead_id)
    return {"calls": [c.model_dump() for c in calls]}


@router.get("/calls/{call_id}")
async def get_call(call_id: str):
    call = await repository.get_call(call_id)
    if not call:
        raise HTTPException(status_code=404, detail="Call not found")
    return {"call": call.model_dump()}


@router.get("/analytics")
async def get_analytics():
    overview = await compute_analytics_overview()
    return overview.model_dump()


@router.get("/notifications")
async def list_notifications():
    items = await repository.list_notifications()
    return {"notifications": [n.model_dump() for n in items]}
