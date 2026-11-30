import asyncio
import uuid
from typing import Any, Dict, Optional

from fastapi import APIRouter, BackgroundTasks, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from app.agent.graph import sales_agent_graph
from app.db.repository import repository
from app.models.schemas import (
    AppointmentBookRequest,
    CallRecord,
    ChatMessage,
    LeadRecord,
    utc_now_iso,
)
from app.services.analytics_service import finalize_call_analytics
from app.services.calendar_service import book_appointment, get_available_slots

router = APIRouter(tags=["Voice Agent"])

# In-memory active session cache keyed by call_id for low-latency turns
_SESSION_CACHE: Dict[str, Dict[str, Any]] = {}


class RestVoiceTurnRequest(BaseModel):
    call_id: str
    lead_id: Optional[str] = None
    text: str
    language: str = "en-IN"


async def _ensure_call_session(call_id: str, language: str = "en-IN", lead_id: Optional[str] = None) -> Dict[str, Any]:
    if call_id in _SESSION_CACHE:
        return _SESSION_CACHE[call_id]

    existing_call = await repository.get_call(call_id)
    if existing_call:
        lead = await repository.get_lead(existing_call.lead_id)
        profile = (
            {
                "name": None if lead.name == "Anonymous Prospect" else lead.name,
                "email": lead.email,
                "phone": lead.phone,
                "company": lead.company,
                "budget_inr": lead.budget_inr,
                "timeline": lead.timeline,
                "requirements": lead.requirements,
                "interest_level": lead.interest_level,
            }
            if lead
            else {}
        )
        session = {
            "call": existing_call,
            "lead_id": existing_call.lead_id,
            "extracted_profile": profile,
            "available_slots": [],
            "pending_slot": None,
            "booked_appointment": None,
        }
        _SESSION_CACHE[call_id] = session
        return session

    resolved_lead_id = lead_id or f"lead_{uuid.uuid4().hex[:10]}"
    lead = await repository.get_lead(resolved_lead_id)
    if not lead:
        lead = LeadRecord(id=resolved_lead_id, status="New")
        await repository.upsert_lead(lead)

    call = CallRecord(
        call_id=call_id,
        lead_id=resolved_lead_id,
        language=language,
        status="active",
        consent_given=True,
    )
    await repository.upsert_call(call)

    session = {
        "call": call,
        "lead_id": resolved_lead_id,
        "extracted_profile": {},
        "available_slots": [],
        "pending_slot": None,
        "booked_appointment": None,
    }
    _SESSION_CACHE[call_id] = session
    return session


async def process_voice_turn(call_id: str, text: str, language: str = "en-IN", lead_id: Optional[str] = None) -> Dict[str, Any]:
    session = await _ensure_call_session(call_id, language=language, lead_id=lead_id)
    call: CallRecord = session["call"]

    user_msg = ChatMessage(
        id=f"msg_{uuid.uuid4().hex[:8]}",
        role="customer",
        text=text.strip(),
        language=language,
    )
    call.transcript.append(user_msg)

    history = [{"role": m.role, "text": m.text} for m in call.transcript[:-1]]
    result = await sales_agent_graph.ainvoke(
        {
            "call_id": call_id,
            "lead_id": session["lead_id"],
            "language": language,
            "user_message": text.strip(),
            "history": history,
            "extracted_profile": session["extracted_profile"],
            "available_slots": session["available_slots"],
            "pending_slot": session["pending_slot"],
            "booked_appointment": session["booked_appointment"],
            "tools_used": [],
        }
    )

    session["extracted_profile"] = result.get("extracted_profile", session["extracted_profile"])
    session["available_slots"] = result.get("available_slots", session["available_slots"])
    session["pending_slot"] = result.get("pending_slot")
    session["booked_appointment"] = result.get("booked_appointment", session["booked_appointment"])

    reply_text = result.get("reply", "Could you please repeat that?")
    tools_used = result.get("tools_used", [])

    agent_msg = ChatMessage(
        id=f"msg_{uuid.uuid4().hex[:8]}",
        role="agent",
        text=reply_text,
        language=language,
        tools_used=tools_used,
    )
    call.transcript.append(agent_msg)
    call.sentiment = result.get("sentiment", call.sentiment)
    call.sentiment_score = result.get("sentiment_score", call.sentiment_score)
    await repository.upsert_call(call)

    lead = await repository.get_lead(session["lead_id"])
    return {
        "type": "agent_reply",
        "call_id": call_id,
        "lead_id": session["lead_id"],
        "text": reply_text,
        "tools_used": tools_used,
        "lead": lead.model_dump() if lead else None,
        "sentiment": call.sentiment,
        "sentiment_score": call.sentiment_score,
        "available_slots": session["available_slots"],
        "pending_slot": session["pending_slot"],
        "booked_appointment": session["booked_appointment"],
        "confirmation_required": result.get("confirmation_required", False),
        "rag_hits": result.get("rag_hits", []),
    }


@router.websocket("/ws/voice/{call_id}")
async def voice_websocket(websocket: WebSocket, call_id: str):
    await websocket.accept()
    language = websocket.query_params.get("language", "en-IN")
    session = await _ensure_call_session(call_id, language=language)
    call: CallRecord = session["call"]
    agent_cfg = await repository.get_agent_settings()

    if not call.transcript:
        greeting_msg = ChatMessage(
            id=f"msg_{uuid.uuid4().hex[:8]}",
            role="agent",
            text=agent_cfg.greeting,
            language=language,
        )
        call.transcript.append(greeting_msg)
        await repository.upsert_call(call)

    lead = await repository.get_lead(session["lead_id"])
    slots = [s.model_dump() for s in await get_available_slots(days_ahead=3) if s.available][:4]
    await websocket.send_json(
        {
            "type": "greeting",
            "call_id": call_id,
            "lead_id": session["lead_id"],
            "text": agent_cfg.greeting,
            "lead": lead.model_dump() if lead else None,
            "available_slots": slots,
        }
    )

    try:
        while True:
            payload = await websocket.receive_json()
            event_type = payload.get("type", "customer_message")

            if event_type == "customer_message":
                user_text = (payload.get("text") or "").strip()
                if not user_text:
                    continue
                msg_lang = payload.get("language", language)
                resp = await process_voice_turn(call_id, user_text, language=msg_lang)
                await websocket.send_json(resp)

            elif event_type == "confirm_booking":
                slot_id = payload.get("slot_id")
                cust_name = (payload.get("customer_name") or session["extracted_profile"].get("name") or "").strip()
                cust_email = (payload.get("customer_email") or session["extracted_profile"].get("email") or "").strip()
                if not cust_name or not cust_email:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "message": "Customer name and email are required to confirm an appointment.",
                        }
                    )
                    continue
                appt = await book_appointment(
                    AppointmentBookRequest(
                        lead_id=session["lead_id"],
                        call_id=call_id,
                        slot_id=slot_id,
                        customer_name=cust_name,
                        customer_email=cust_email,
                        topic=f"Demo: {session['extracted_profile'].get('requirements') or 'CloudStock Pro'}",
                        confirmed=True,
                    )
                )
                session["booked_appointment"] = appt.model_dump()
                session["pending_slot"] = None
                confirm_text = (
                    f"Confirmed! Your demo is scheduled for {appt.date} at {appt.start_time}. "
                    f"An invite has been logged for {appt.customer_email}."
                )
                call.transcript.append(
                    ChatMessage(
                        id=f"msg_{uuid.uuid4().hex[:8]}",
                        role="agent",
                        text=confirm_text,
                        language=language,
                        tools_used=["book_appointment"],
                    )
                )
                await repository.upsert_call(call)
                lead = await repository.get_lead(session["lead_id"])
                await websocket.send_json(
                    {
                        "type": "agent_reply",
                        "call_id": call_id,
                        "lead_id": session["lead_id"],
                        "text": confirm_text,
                        "tools_used": ["book_appointment"],
                        "lead": lead.model_dump() if lead else None,
                        "booked_appointment": appt.model_dump(),
                        "confirmation_required": False,
                    }
                )

            elif event_type == "end_call":
                call.ended_at = utc_now_iso()
                call.status = "completed"
                await repository.upsert_call(call)
                asyncio.create_task(finalize_call_analytics(call_id))
                await websocket.send_json({"type": "call_ended", "call_id": call_id})
                break

    except WebSocketDisconnect:
        if call.status == "active" and len(call.transcript) > 1:
            call.ended_at = utc_now_iso()
            await repository.upsert_call(call)
            asyncio.create_task(finalize_call_analytics(call_id))


@router.post("/api/voice/turn")
async def rest_voice_turn(req: RestVoiceTurnRequest):
    return await process_voice_turn(req.call_id, req.text, language=req.language, lead_id=req.lead_id)


@router.post("/api/voice/end/{call_id}")
async def rest_end_call(call_id: str, background_tasks: BackgroundTasks):
    call = await repository.get_call(call_id)
    if call:
        call.ended_at = utc_now_iso()
        call.status = "completed"
        await repository.upsert_call(call)
        background_tasks.add_task(finalize_call_analytics, call_id)
    return {"status": "ending", "call_id": call_id}
