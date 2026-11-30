from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app  # noqa: E402
from app.models.schemas import LeadProfile  # noqa: E402
from app.rag.pdf_processor import chunk_pages, validate_pdf_bytes  # noqa: E402
from app.services.lead_scorer import calculate_lead_score  # noqa: E402


def test_lead_scorer_hot_warm_cold():
    hot_profile = LeadProfile(
        name="Vikram",
        email="vikram@acme.in",
        budget_inr=50000,
        timeline="this month",
        requirements="Inventory management software for 2,000 SKUs and GST billing",
        interest_level="high",
    )
    score, tier, breakdown = calculate_lead_score(hot_profile, sentiment_score=0.5, message_count=5)
    assert score >= 70
    assert tier == "Hot"
    assert breakdown.budget_points == 35

    cold_profile = LeadProfile(requirements="just browsing")
    c_score, c_tier, _ = calculate_lead_score(cold_profile)
    assert c_score < 40
    assert c_tier == "Cold"


def test_pdf_validation_and_chunking():
    with pytest.raises(Exception):
        validate_pdf_bytes("notes.txt", b"hello")
    with pytest.raises(Exception):
        validate_pdf_bytes("fake.pdf", b"not-a-pdf")

    validate_pdf_bytes("valid.pdf", b"%PDF-1.4 sample")
    chunks = chunk_pages([(1, "A " * 400)], chunk_size=250, overlap=40)
    assert len(chunks) >= 2
    assert chunks[0]["page"] == 1


def test_end_to_end_api_and_voice_flow():
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        # Verify seeded RAG knowledge search
        rag = client.get("/api/knowledge/search", params={"q": "Growth Plan price 10000 SKUs"})
        assert rag.status_code == 200
        assert len(rag.json()["hits"]) >= 1

        # Simulate multi-turn voice call via WebSocket
        call_id = "call_test_e2e_01"
        with client.websocket_connect(f"/ws/voice/{call_id}?language=en-IN") as ws:
            greeting = ws.receive_json()
            assert greeting["type"] == "greeting"
            lead_id = greeting["lead_id"]

            # Turn 1: Requirements + budget
            ws.send_json({
                "type": "customer_message",
                "text": "Hello, I need inventory management software for 2,000 products. My budget is ₹50,000 and we want to start this month.",
            })
            r1 = ws.receive_json()
            assert r1["type"] == "agent_reply"
            assert r1["lead"]["score"] >= 70
            assert r1["lead"]["tier"] == "Hot"
            assert "calculate_lead_score" in r1["tools_used"]

            # Turn 2: Ask for demo + provide name and email
            ws.send_json({
                "type": "customer_message",
                "text": "My name is Priya Sharma and my email is priya@sharmaretail.in. Please schedule a demo for the first slot.",
            })
            r2 = ws.receive_json()
            assert r2["confirmation_required"] is True
            assert r2["pending_slot"] is not None
            assert r2["booked_appointment"] is None  # Guarded until explicit confirmation!

            # Turn 3: Explicit confirmation
            ws.send_json({"type": "customer_message", "text": "Yes, please confirm and book it."})
            r3 = ws.receive_json()
            assert r3["booked_appointment"] is not None
            assert "book_appointment" in r3["tools_used"]
            slot_id = r3["booked_appointment"]["slot_id"]

            ws.send_json({"type": "end_call"})
            ended = ws.receive_json()
            assert ended["type"] == "call_ended"

        # Verify conflict prevention on already-booked slot
        conflict = client.post(
            "/api/appointments/book",
            json={
                "lead_id": lead_id,
                "slot_id": slot_id,
                "customer_name": "Another User",
                "customer_email": "other@example.com",
                "confirmed": True,
            },
        )
        assert conflict.status_code == 409

        # Verify confirmation required guard on REST endpoint
        unconfirmed = client.post(
            "/api/appointments/book",
            json={
                "lead_id": lead_id,
                "slot_id": slot_id,
                "customer_name": "Another User",
                "customer_email": "other@example.com",
                "confirmed": False,
            },
        )
        assert unconfirmed.status_code == 400

        # Verify Analytics & Notifications
        analytics = client.get("/api/analytics")
        assert analytics.status_code == 200
        assert analytics.json()["booked_appointments"] >= 1

        notifs = client.get("/api/notifications")
        assert notifs.status_code == 200
        assert any(n["to_email"] == "priya@sharmaretail.in" for n in notifs.json()["notifications"])
