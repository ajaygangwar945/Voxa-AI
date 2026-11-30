from fastapi import APIRouter

from app.db.repository import repository
from app.models.schemas import AppointmentBookRequest
from app.services.calendar_service import book_appointment, cancel_appointment, get_available_slots

router = APIRouter(prefix="/api/appointments", tags=["Appointments"])


@router.get("")
async def list_appointments():
    appts = await repository.list_appointments()
    return {"appointments": [a.model_dump() for a in appts]}


@router.get("/slots")
async def list_slots(days_ahead: int = 5):
    slots = await get_available_slots(days_ahead=days_ahead)
    return {"slots": [s.model_dump() for s in slots]}


@router.post("/book")
async def create_appointment(req: AppointmentBookRequest):
    appt = await book_appointment(req)
    return {"appointment": appt.model_dump()}


@router.post("/{appt_id}/cancel")
async def cancel_existing_appointment(appt_id: str):
    appt = await cancel_appointment(appt_id)
    return {"appointment": appt.model_dump()}
