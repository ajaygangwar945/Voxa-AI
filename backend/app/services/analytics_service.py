from collections import Counter
from datetime import datetime
from typing import Dict, List, Tuple

from app.config import settings
from app.db.repository import repository
from app.models.schemas import AnalyticsOverview, SentimentLabel, utc_now_iso

try:
    from google import genai  # type: ignore
except ImportError:  # pragma: no cover
    genai = None


POSITIVE_WORDS = {
    "great", "good", "interested", "yes", "sure", "perfect", "awesome",
    "love", "confirm", "book", "sounds good", "helpful", "ready", "excellent",
}
NEGATIVE_WORDS = {
    "no", "not interested", "expensive", "costly", "cancel", "stop",
    "bad", "confusing", "too high", "later", "waste", "never",
}


def analyse_text_sentiment(text: str) -> Tuple[SentimentLabel, float]:
    lowered = text.lower()
    pos_hits = sum(1 for w in POSITIVE_WORDS if w in lowered)
    neg_hits = sum(1 for w in NEGATIVE_WORDS if w in lowered)
    score = round(max(-1.0, min(1.0, (pos_hits - neg_hits) * 0.3)), 2)
    if score > 0.15:
        return "positive", score
    if score < -0.15:
        return "negative", score
    return "neutral", score


def _extract_faqs(customer_messages: List[str]) -> List[str]:
    faqs: List[str] = []
    for msg in customer_messages:
        clean = msg.strip()
        if "?" in clean or any(
            clean.lower().startswith(w) for w in ("how", "what", "does", "can", "do you", "price", "cost")
        ):
            faqs.append(clean[:120])
    return faqs[:5]


def _gemini_summarize(transcript_lines: List[str]) -> Optional[Tuple[str, str]]:
    if not settings.use_gemini or genai is None or not transcript_lines:
        return None
    try:
        client = genai.Client(api_key=settings.gemini_api_key)
        prompt = (
            "Summarize this sales call in 2 concise sentences and provide 1 concrete sales follow-up action.\n"
            "Return format:\nSUMMARY: <text>\nNEXT_ACTION: <text>\n\n"
            + "\n".join(transcript_lines[-20:])
        )
        resp = client.models.generate_content(model=settings.gemini_model, contents=prompt)
        raw = (resp.text or "").strip()
        summary = ""
        next_action = ""
        for line in raw.splitlines():
            if line.upper().startswith("SUMMARY:"):
                summary = line.split(":", 1)[1].strip()
            elif line.upper().startswith("NEXT_ACTION:"):
                next_action = line.split(":", 1)[1].strip()
        if summary:
            return summary, next_action or "Follow up with tailored product deck."
    except Exception:
        return None
    return None


async def finalize_call_analytics(call_id: str) -> None:
    """Background worker task: summarize transcript, compute sentiment & FAQs."""
    call = await repository.get_call(call_id)
    if not call:
        return

    call.status = "completed"
    call.ended_at = call.ended_at or utc_now_iso()
    try:
        t0 = datetime.fromisoformat(call.started_at)
        t1 = datetime.fromisoformat(call.ended_at)
        call.duration_sec = max(1, int((t1 - t0).total_seconds()))
    except Exception:
        call.duration_sec = max(15, len(call.transcript) * 12)

    customer_msgs = [m.text for m in call.transcript if m.role == "customer"]
    if customer_msgs:
        scores = [analyse_text_sentiment(t)[1] for t in customer_msgs]
        avg_score = round(sum(scores) / len(scores), 2)
        call.sentiment_score = avg_score
        call.sentiment = "positive" if avg_score > 0.15 else ("negative" if avg_score < -0.15 else "neutral")

    call.key_faqs = _extract_faqs(customer_msgs)

    lead = await repository.get_lead(call.lead_id)
    if lead:
        call.lead_score_snapshot = lead.score
        call.lead_tier_snapshot = lead.tier

    lines = [f"{m.role.upper()}: {m.text}" for m in call.transcript]
    gemini_res = _gemini_summarize(lines)
    if gemini_res:
        call.summary, call.next_action = gemini_res
    else:
        lead_name = lead.name if lead else "Prospect"
        req = lead.requirements if lead and lead.requirements else "software evaluation"
        budget = f"INR {lead.budget_inr:,}" if lead and lead.budget_inr else "unspecified budget"
        tier = lead.tier if lead else "Cold"
        status_note = lead.status if lead else "New"
        call.summary = (
            f"{lead_name} discussed {req} with {budget}. "
            f"Lead classified as {tier} ({lead.score if lead else 0}/100); current status: {status_note}."
        )
        call.next_action = (
            "Prepare live product demo and pricing sheet for scheduled slot."
            if status_note == "Demo Booked"
            else "Send product brochure email and follow up within 24 hours."
        )

    await repository.upsert_call(call)


async def compute_analytics_overview() -> AnalyticsOverview:
    calls = await repository.list_calls()
    leads = await repository.list_leads()
    appts = await repository.list_appointments(status="confirmed")

    completed = [c for c in calls if c.status == "completed"]
    hot = sum(1 for l in leads if l.tier == "Hot")
    warm = sum(1 for l in leads if l.tier == "Warm")
    cold = sum(1 for l in leads if l.tier == "Cold")
    qualified = sum(1 for l in leads if l.status in ("Qualified", "Demo Booked", "Closed"))

    avg_score = round(sum(l.score for l in leads) / len(leads), 1) if leads else 0.0
    avg_dur = round(sum(c.duration_sec for c in completed) / len(completed), 1) if completed else 0.0
    conv_rate = round((len(appts) / len(leads)) * 100, 1) if leads else 0.0

    sentiment_counts: Dict[str, int] = {"positive": 0, "neutral": 0, "negative": 0}
    faq_counter: Counter = Counter()
    for c in calls:
        sentiment_counts[c.sentiment] = sentiment_counts.get(c.sentiment, 0) + 1
        for faq in c.key_faqs:
            faq_counter[faq] += 1

    top_faqs = [{"question": q, "count": cnt} for q, cnt in faq_counter.most_common(6)]

    return AnalyticsOverview(
        total_calls=len(calls),
        completed_calls=len(completed),
        total_leads=len(leads),
        qualified_leads=qualified,
        hot_leads=hot,
        warm_leads=warm,
        cold_leads=cold,
        booked_appointments=len(appts),
        conversion_rate=conv_rate,
        avg_lead_score=avg_score,
        avg_call_duration_sec=avg_dur,
        sentiment_breakdown=sentiment_counts,
        top_faqs=top_faqs,
    )
