import smtplib
import uuid
from email.message import EmailMessage

from app.config import settings
from app.db.repository import repository
from app.models.schemas import AppointmentRecord, EmailNotification, LeadRecord


async def _dispatch_email(to_email: str, subject: str, body: str, kind: str) -> EmailNotification:
    status_label = "simulated"
    if settings.use_smtp:
        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = settings.smtp_from
            msg["To"] = to_email
            msg.set_content(body)
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=5) as server:
                server.starttls()
                server.login(settings.smtp_user, settings.smtp_password)
                server.send_message(msg)
            status_label = "sent"
        except Exception:
            status_label = "simulated"

    notification = EmailNotification(
        id=f"notif_{uuid.uuid4().hex[:10]}",
        to_email=to_email,
        subject=subject,
        body=body,
        kind=kind,  # type: ignore[arg-type]
        status=status_label,  # type: ignore[arg-type]
    )
    return await repository.add_notification(notification)


async def send_appointment_confirmation(appt: AppointmentRecord) -> EmailNotification:
    subject = f"Confirmed: {appt.topic} on {appt.date} at {appt.start_time}"
    body = (
        f"Hi {appt.customer_name},\n\n"
        f"Your product demonstration is confirmed for {appt.date} from {appt.start_time} to {appt.end_time}.\n"
        f"Topic: {appt.topic}\n"
        f"Booking Reference: {appt.id}\n\n"
        f"Thank you for speaking with Voxa-AI!"
    )
    return await _dispatch_email(appt.customer_email, subject, body, "appointment_confirmation")


async def send_hot_lead_alert(lead: LeadRecord) -> EmailNotification:
    subject = f"Hot Lead Alert: {lead.name} (Score {lead.score}/100)"
    body = (
        f"Lead {lead.name} ({lead.email or 'no email'}) scored {lead.score}/100 ({lead.tier}).\n"
        f"Budget: INR {lead.budget_inr or 'N/A'}\n"
        f"Timeline: {lead.timeline or 'N/A'}\n"
        f"Requirements: {lead.requirements or 'N/A'}"
    )
    return await _dispatch_email("sales-team@cloudstock.local", subject, body, "hot_lead_alert")
