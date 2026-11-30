import uuid
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import HTTPException, status

from app.config import settings
from app.db.repository import repository
from app.models.schemas import AppointmentBookRequest, AppointmentRecord, AppointmentSlot
from app.services.email_service import send_appointment_confirmation


async def get_available_slots(days_ahead: int = 5) -> List[AppointmentSlot]:
    """Generate business-hour slots for upcoming weekdays and mark booked slots unavailable."""
    agent_cfg = await repository.get_agent_settings()
    booked = await repository.list_appointments(status="confirmed")
    booked_slot_ids = {a.slot_id for a in booked}

    now = datetime.now(timezone.utc)
    start_hour = agent_cfg.business_hours_start
    end_hour = agent_cfg.business_hours_end
    duration = agent_cfg.slot_duration_min

    slots: List[AppointmentSlot] = []
    day_offset = 0
    collected_days = 0
    while collected_days < days_ahead and day_offset < 14:
        day = (now + timedelta(days=day_offset)).date()
        day_offset += 1
        if day.weekday() >= 5:  # Skip Saturday/Sunday
            continue
        collected_days += 1

        cursor = datetime(day.year, day.month, day.day, start_hour, 0, tzinfo=timezone.utc)
        day_end = datetime(day.year, day.month, day.day, end_hour, 0, tzinfo=timezone.utc)

        # Keep clean demo slots on today + next weekdays
        while cursor + timedelta(minutes=duration) <= day_end:
            slot_end = cursor + timedelta(minutes=duration)
            if cursor > now + timedelta(minutes=15):
                slot_id = cursor.strftime("%Y-%m-%d_%H%M")
                slots.append(
                    AppointmentSlot(
                        slot_id=slot_id,
                        date=cursor.strftime("%Y-%m-%d"),
                        start_time=cursor.strftime("%H:%M UTC"),
                        end_time=slot_end.strftime("%H:%M UTC"),
                        iso_start=cursor.isoformat(),
                        iso_end=slot_end.isoformat(),
                        available=slot_id not in booked_slot_ids,
                    )
                )
            cursor = slot_end
    return slots


def _try_google_calendar_event(appt: AppointmentRecord) -> Optional[str]:
    if not settings.use_google_calendar:
        return None
    try:
        from google.oauth2 import service_account  # type: ignore
        from googleapiclient.discovery import build  # type: ignore

        creds = service_account.Credentials.from_service_account_file(
            settings.google_calendar_credentials_path,
            scopes=["https://www.googleapis.com/auth/calendar"],
        )
        service = build("calendar", "v3", credentials=creds)
        event = {
            "summary": f"{appt.topic} — {appt.customer_name}",
            "description": f"Booked by Voxa-AI Sales Agent. Lead ID: {appt.lead_id}",
            "start": {"dateTime": appt.iso_start},
            "end": {"dateTime": appt.iso_end},
            "attendees": [{"email": appt.customer_email}],
        }
        created = service.events().insert(calendarId=settings.google_calendar_id, body=event).execute()
        return created.get("id")
    except Exception:
        return None


async def book_appointment(req: AppointmentBookRequest) -> AppointmentRecord:
    """Validate confirmation & slot availability before persisting a meeting."""
    if not req.confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Explicit customer confirmation is required before booking an appointment.",
        )

    slots = await get_available_slots(days_ahead=5)
    target = next((s for s in slots if s.slot_id == req.slot_id), None)
    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Slot '{req.slot_id}' does not exist in upcoming business hours.",
        )
    if not target.available:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Slot '{req.slot_id}' has already been booked.",
        )

    appt = AppointmentRecord(
        id=f"appt_{uuid.uuid4().hex[:10]}",
        lead_id=req.lead_id,
        call_id=req.call_id,
        customer_name=req.customer_name,
        customer_email=req.customer_email,
        slot_id=target.slot_id,
        date=target.date,
        start_time=target.start_time,
        end_time=target.end_time,
        iso_start=target.iso_start,
        iso_end=target.iso_end,
        topic=req.topic,
        status="confirmed",
        calendar_provider="local",
    )

    ext_id = _try_google_calendar_event(appt)
    if ext_id:
        appt.calendar_provider = "google_calendar"
        appt.external_event_id = ext_id

    await repository.upsert_appointment(appt)

    lead = await repository.get_lead(req.lead_id)
    if lead:
        lead.status = "Demo Booked"
        if req.customer_name and lead.name == "Anonymous Prospect":
            lead.name = req.customer_name
        if req.customer_email and not lead.email:
            lead.email = req.customer_email
        await repository.upsert_lead(lead)

    await send_appointment_confirmation(appt)
    return appt


async def cancel_appointment(appt_id: str) -> AppointmentRecord:
    appt = await repository.get_appointment(appt_id)
    if not appt:
        raise HTTPException(status_code=404, detail="Appointment not found")
    appt.status = "cancelled"
    return await repository.upsert_appointment(appt)
