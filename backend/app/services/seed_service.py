from app.auth.security import hash_password
from app.db.repository import repository
from app.models.schemas import (
    CallRecord,
    ChatMessage,
    KnowledgeDocument,
    LeadProfile,
    LeadRecord,
    ScoreBreakdown,
)
from app.rag.pdf_processor import chunk_pages
from app.rag.vector_store import vector_store
from app.services.lead_scorer import calculate_lead_score


CLOUDSTOCK_GUIDE_PAGES = [
    (
        1,
        "CloudStock Pro Product Overview: CloudStock Pro is an enterprise-ready cloud inventory, "
        "warehouse management, and GST billing SaaS built for retail, wholesale, and D2C teams. "
        "It supports real-time SKU tracking from 500 up to 500,000 products across multiple warehouses, "
        "barcode/QR scanning, low-stock reorder alerts, and automated purchase order workflows.",
    ),
    (
        2,
        "CloudStock Pro Pricing Plans (INR): Starter Plan costs INR 18,000 per year for up to 1,000 SKUs "
        "and 3 team users. Growth Plan costs INR 45,000 per year for up to 10,000 SKUs, 3 warehouses, "
        "15 users, Tally & Shopify integrations, and priority support. Enterprise Plan starts at INR 95,000 "
        "per year with unlimited warehouses, custom ERP API webhooks, and a dedicated account manager.",
    ),
    (
        3,
        "Onboarding, Security & Support: Typical onboarding takes 3 to 5 business days including CSV/Excel "
        "catalog migration. Data is encrypted at rest (AES-256) and in transit (TLS 1.3) with role-based access control. "
        "A 14-day free pilot and 30-minute live sales demonstration are available for qualified teams.",
    ),
]


async def seed_initial_data() -> None:
    """Populate initial demo knowledge, admin user, and sample CRM records if empty."""
    existing_admin = await repository.get_user_by_email("admin@voxa-ai.local")
    if not existing_admin:
        await repository.create_user(
            {
                "id": "user_admin_1",
                "name": "Sales Admin",
                "email": "admin@voxa-ai.local",
                "password_hash": hash_password("voxa1234"),
                "role": "admin",
                "created_at": "2026-11-26T00:00:00+00:00",
            }
        )

    docs = await repository.list_knowledge_docs()
    if not docs:
        chunks = chunk_pages(CLOUDSTOCK_GUIDE_PAGES, chunk_size=450, overlap=60)
        doc_id = "doc_cloudstock_guide"
        count = vector_store.ingest_chunks(
            doc_id=doc_id,
            filename="CloudStock_Pro_Product_Guide.pdf",
            chunks=chunks,
        )
        await repository.upsert_knowledge_doc(
            KnowledgeDocument(
                doc_id=doc_id,
                filename="CloudStock_Pro_Product_Guide.pdf",
                size_bytes=4280,
                chunk_count=count,
                uploaded_by="system_seed",
                preview=str(chunks[0]["content"])[:180],
            )
        )

    leads = await repository.list_leads()
    if not leads:
        p1 = LeadProfile(
            name="Rohan Mehta",
            email="rohan@mehtatraders.in",
            company="Mehta Wholesale",
            budget_inr=50000,
            timeline="this month",
            requirements="Inventory management for 2,000 products and GST billing",
            interest_level="high",
        )
        s1, t1, b1 = calculate_lead_score(p1, sentiment_score=0.6, message_count=5)
        await repository.upsert_lead(
            LeadRecord(
                id="lead_demo_01",
                name=p1.name or "Rohan Mehta",
                email=p1.email,
                company=p1.company,
                budget_inr=p1.budget_inr,
                timeline=p1.timeline,
                requirements=p1.requirements,
                interest_level="high",
                score=s1,
                tier=t1,
                status="Qualified",
                score_breakdown=b1,
            )
        )

        p2 = LeadProfile(
            name="Ananya Nair",
            email="ananya@keralaspice.co",
            company="Kerala Spice Co.",
            budget_inr=25000,
            timeline="next quarter",
            requirements="Multi-warehouse stock sync with Shopify",
            interest_level="medium",
        )
        s2, t2, b2 = calculate_lead_score(p2, sentiment_score=0.2, message_count=3)
        await repository.upsert_lead(
            LeadRecord(
                id="lead_demo_02",
                name=p2.name or "Ananya Nair",
                email=p2.email,
                company=p2.company,
                budget_inr=p2.budget_inr,
                timeline=p2.timeline,
                requirements=p2.requirements,
                interest_level="medium",
                score=s2,
                tier=t2,
                status="Contacted",
                score_breakdown=b2,
            )
        )

        await repository.upsert_call(
            CallRecord(
                call_id="call_demo_01",
                lead_id="lead_demo_01",
                language="en-IN",
                status="completed",
                consent_given=True,
                duration_sec=142,
                sentiment="positive",
                sentiment_score=0.6,
                summary=(
                    "Rohan Mehta from Mehta Wholesale is evaluating inventory management for 2,000 products "
                    "with an INR 50,000 budget and aims to deploy this month. Qualified as a Hot lead (95/100)."
                ),
                next_action="Confirm 30-minute Growth Plan walkthrough with technical sales rep.",
                key_faqs=["Does CloudStock Pro support GST billing and 2,000 SKUs?"],
                lead_score_snapshot=s1,
                lead_tier_snapshot=t1,
                transcript=[
                    ChatMessage(
                        id="m1",
                        role="customer",
                        text="Hi, I need inventory management software for around 2,000 products. My budget is 50,000.",
                    ),
                    ChatMessage(
                        id="m2",
                        role="agent",
                        text="Our Growth Plan at INR 45,000/year supports up to 10,000 SKUs, GST billing, and 3 warehouses. When are you looking to get started?",
                        tools_used=["search_knowledge", "calculate_lead_score", "save_customer"],
                    ),
                ],
            )
        )
