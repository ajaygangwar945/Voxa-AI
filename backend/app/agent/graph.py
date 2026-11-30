import re
from typing import Any, Dict, List, Optional

from langgraph.graph import END, START, StateGraph

from app.agent.prompts import build_system_prompt
from app.agent.state import SalesAgentState
from app.agent.tools import (
    tool_analyse_sentiment,
    tool_book_appointment,
    tool_calculate_lead_score,
    tool_check_availability,
    tool_save_customer,
    tool_search_knowledge,
)
from app.config import settings
from app.db.repository import repository

try:
    from google import genai  # type: ignore
    from google.genai import types as genai_types  # type: ignore
except ImportError:  # pragma: no cover
    genai = None
    genai_types = None


EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?91[\s-]?)?[6-9]\d{9}\b")
NAME_RE = re.compile(
    r"(?:my name is|i am|i'm|this is)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)",
    re.IGNORECASE,
)


def _extract_budget_inr(text: str) -> Optional[int]:
    lowered = text.lower().replace(",", "")
    # e.g. 1.5 lakh / 2 lakhs
    lakh_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:lakh|lakhs|lac|lacs)\b", lowered)
    if lakh_match:
        return int(float(lakh_match.group(1)) * 100000)
    # e.g. 50k
    k_match = re.search(r"(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d+)?)\s*k\b", lowered)
    if k_match:
        return int(float(k_match.group(1)) * 1000)
    # e.g. budget is 50000 or ₹50000
    num_match = re.search(r"(?:budget|around|spend|₹|rs\.?|inr)\s*(?:is|of)?\s*(\d{4,7})\b", lowered)
    if num_match:
        return int(num_match.group(1))
    return None


def _extract_profile_updates(text: str, existing: Dict[str, Any]) -> Dict[str, Any]:
    updated = dict(existing)
    lowered = text.lower()

    email_m = EMAIL_RE.search(text)
    if email_m:
        updated["email"] = email_m.group(0)

    phone_m = PHONE_RE.search(text)
    if phone_m:
        updated["phone"] = phone_m.group(0)

    name_m = NAME_RE.search(text)
    if name_m:
        candidate = name_m.group(1).strip()
        if candidate.lower() not in ("looking", "interested", "calling", "here", "ready"):
            updated["name"] = candidate.title()

    budget = _extract_budget_inr(text)
    if budget is not None:
        updated["budget_inr"] = budget

    # Timeline detection
    timeline_patterns = [
        r"\b(immediately|asap|right away|this week|today|this month|next month|this quarter|next week|\d+\s*(?:weeks?|months?|days?))\b"
    ]
    for pat in timeline_patterns:
        tm = re.search(pat, lowered)
        if tm:
            updated["timeline"] = tm.group(1)
            break

    # Requirements detection
    req_keywords = (
        "inventory", "warehouse", "stock", "billing", "gst", "erp",
        "crm", "pos", "software", "analytics", "products", "sku", "automation",
    )
    if any(k in lowered for k in req_keywords) or "looking for" in lowered or "need " in lowered:
        prev_req = updated.get("requirements") or ""
        snippet = text.strip()[:140]
        if snippet not in prev_req:
            updated["requirements"] = f"{prev_req}; {snippet}".strip("; ") if prev_req else snippet

    # Interest level
    if any(k in lowered for k in ("demo", "book", "purchase", "buy", "interested", "schedule", "pricing", "sign up")):
        updated["interest_level"] = "high"
    elif "interest_level" not in updated:
        updated["interest_level"] = "medium"

    return updated


def _is_confirmation(text: str) -> bool:
    lowered = text.lower().strip()
    return any(
        k in lowered
        for k in ("yes", "confirm", "book it", "go ahead", "sure", "sounds good", "lock it", "please book", "okay book")
    )


def _wants_demo(text: str) -> bool:
    lowered = text.lower()
    return any(
        k in lowered
        for k in ("demo", "appointment", "meeting", "schedule", "slot", "book", "call with", "representative", "available")
    )


async def node_perceive_and_extract(state: SalesAgentState) -> Dict[str, Any]:
    text = state.get("user_message", "")
    tools_used = list(state.get("tools_used") or [])

    sent = tool_analyse_sentiment(text)
    tools_used.append("analyse_sentiment")

    existing_profile = dict(state.get("extracted_profile") or {})
    merged_profile = _extract_profile_updates(text, existing_profile)

    msg_count = len(state.get("history") or []) + 1
    lead = await tool_save_customer(
        lead_id=state["lead_id"],
        profile_data=merged_profile,
        sentiment_score=sent["sentiment_score"],
        message_count=msg_count,
    )
    tools_used.extend(["calculate_lead_score", "save_customer"])

    return {
        "extracted_profile": merged_profile,
        "sentiment": sent["sentiment"],
        "sentiment_score": sent["sentiment_score"],
        "lead_score": lead.score,
        "lead_tier": lead.tier,
        "score_breakdown": lead.score_breakdown.model_dump(),
        "tools_used": tools_used,
    }


async def node_retrieve_knowledge(state: SalesAgentState) -> Dict[str, Any]:
    text = state.get("user_message", "")
    tools_used = list(state.get("tools_used") or [])
    hits = tool_search_knowledge(text, top_k=3)
    if hits:
        tools_used.append("search_knowledge")
    return {"rag_hits": hits, "tools_used": tools_used}


async def node_plan_and_act(state: SalesAgentState) -> Dict[str, Any]:
    text = state.get("user_message", "")
    lowered = text.lower()
    profile = dict(state.get("extracted_profile") or {})
    tools_used = list(state.get("tools_used") or [])
    pending_slot = state.get("pending_slot")
    available_slots = list(state.get("available_slots") or [])
    booked = state.get("booked_appointment")
    confirmation_required = False

    # Check if customer selected a slot by option number or date/time
    if not available_slots and (_wants_demo(text) or state.get("lead_score", 0) >= 60):
        available_slots = await tool_check_availability(limit=3)
        tools_used.append("check_availability")

    # Select slot if user picked option 1/2/3 or said "first" / "second"
    if available_slots and not booked:
        chosen = None
        if any(k in lowered for k in ("first", "option 1", "slot 1", "1st")):
            chosen = available_slots[0]
        elif len(available_slots) > 1 and any(k in lowered for k in ("second", "option 2", "slot 2", "2nd")):
            chosen = available_slots[1]
        elif len(available_slots) > 2 and any(k in lowered for k in ("third", "option 3", "slot 3", "3rd")):
            chosen = available_slots[2]
        else:
            for slot in available_slots:
                hhmm = slot["start_time"].split()[0]
                if hhmm in lowered or slot["slot_id"] in lowered:
                    chosen = slot
                    break
        if chosen:
            pending_slot = chosen

    # Execute booking ONLY when pending_slot exists AND user explicitly confirms AND we have name + email
    if pending_slot and not booked and _is_confirmation(text):
        if profile.get("name") and profile.get("email"):
            try:
                booked = await tool_book_appointment(
                    lead_id=state["lead_id"],
                    call_id=state.get("call_id"),
                    slot_id=pending_slot["slot_id"],
                    customer_name=profile["name"],
                    customer_email=profile["email"],
                    topic=f"Demo: {profile.get('requirements') or 'CloudStock Pro'}",
                    confirmed=True,
                )
                tools_used.append("book_appointment")
                pending_slot = None
            except Exception:
                available_slots = await tool_check_availability(limit=3)
                tools_used.append("check_availability")
        else:
            confirmation_required = True
    elif pending_slot and not booked:
        confirmation_required = True
    elif _wants_demo(text) and available_slots and not pending_slot and not booked:
        pending_slot = available_slots[0]
        confirmation_required = True

    return {
        "available_slots": available_slots,
        "pending_slot": pending_slot,
        "booked_appointment": booked,
        "confirmation_required": confirmation_required,
        "tools_used": list(dict.fromkeys(tools_used)),
    }


def _fallback_sales_reply(state: SalesAgentState) -> str:
    profile = state.get("extracted_profile") or {}
    rag_hits = state.get("rag_hits") or []
    booked = state.get("booked_appointment")
    pending_slot = state.get("pending_slot")
    slots = state.get("available_slots") or []
    text = (state.get("user_message") or "").lower()

    if booked:
        return (
            f"Your product demo is confirmed for {booked['date']} at {booked['start_time']}! "
            f"I've sent a calendar confirmation to {booked['customer_email']} and saved your details in our CRM. "
            "Is there anything else you'd like to ask before we wrap up?"
        )

    if pending_slot:
        missing_contact = []
        if not profile.get("name"):
            missing_contact.append("your full name")
        if not profile.get("email"):
            missing_contact.append("your email address")
        if missing_contact:
            needed = " and ".join(missing_contact)
            return (
                f"I can reserve the {pending_slot['date']} at {pending_slot['start_time']} slot for you. "
                f"Could you please share {needed} and confirm if you'd like me to lock it in?"
            )
        return (
            f"Great, {profile['name']}! Shall I confirm your live demo for {pending_slot['date']} "
            f"at {pending_slot['start_time']} and send the invite to {profile['email']}?"
        )

    parts: List[str] = []
    if rag_hits and any(
        w in text for w in ("price", "cost", "plan", "feature", "inventory", "support", "integrate", "how", "what", "gst", "warehouse", "product")
    ):
        snippet = rag_hits[0]["content"]
        short_snippet = snippet[:220].rsplit(" ", 1)[0] if len(snippet) > 220 else snippet
        parts.append(f"Based on our product documentation: {short_snippet}.")

    if not profile.get("requirements"):
        parts.append("Could you tell me a bit about your business requirements and how many SKUs or users you manage?")
    elif not profile.get("budget_inr"):
        parts.append("What monthly or annual budget range are you targeting for this software?")
    elif not profile.get("timeline"):
        parts.append("How soon are you looking to deploy the solution?")
    elif slots:
        slot_str = " or ".join(f"{s['date']} at {s['start_time']}" for s in slots[:2])
        parts.append(
            f"With a budget of INR {profile['budget_inr']:,} and your timeline, CloudStock Pro is a strong fit. "
            f"Would you like to book a live demo? We have slots open on {slot_str}."
        )
    else:
        parts.append("Would you like me to check available times for a personalized product demonstration?")

    return " ".join(parts)


async def node_generate_response(state: SalesAgentState) -> Dict[str, Any]:
    agent_cfg = await repository.get_agent_settings()
    profile = state.get("extracted_profile") or {}
    rag_hits = state.get("rag_hits") or []
    slots = state.get("available_slots") or []
    pending_slot = state.get("pending_slot")
    booked = state.get("booked_appointment")

    # If just booked, craft guaranteed accurate confirmation text
    if booked and "book_appointment" in (state.get("tools_used") or []):
        return {"reply": _fallback_sales_reply(state)}

    if settings.use_gemini and genai is not None:
        try:
            client = genai.Client(api_key=settings.gemini_api_key)
            system_prompt = build_system_prompt(
                agent_cfg=agent_cfg,
                profile=profile,
                lead_score=state.get("lead_score", 20),
                lead_tier=state.get("lead_tier", "Cold"),
                rag_hits=rag_hits,
                available_slots=slots,
                pending_slot=pending_slot,
                language=state.get("language", agent_cfg.default_language),
            )
            history_lines = "\n".join(
                f"{m['role'].upper()}: {m['text']}" for m in (state.get("history") or [])[-8:]
            )
            prompt = (
                f"Recent conversation:\n{history_lines}\n\n"
                f"CUSTOMER: {state.get('user_message', '')}\n"
                "AGENT:"
            )
            response = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=genai_types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    temperature=0.35,
                    max_output_tokens=220,
                ),
            )
            text = (response.text or "").strip()
            if text:
                return {"reply": text}
        except Exception:
            pass

    return {"reply": _fallback_sales_reply(state)}


def build_sales_agent_graph():
    workflow = StateGraph(SalesAgentState)
    workflow.add_node("perceive_and_extract", node_perceive_and_extract)
    workflow.add_node("retrieve_knowledge", node_retrieve_knowledge)
    workflow.add_node("plan_and_act", node_plan_and_act)
    workflow.add_node("generate_response", node_generate_response)

    workflow.add_edge(START, "perceive_and_extract")
    workflow.add_edge("perceive_and_extract", "retrieve_knowledge")
    workflow.add_edge("retrieve_knowledge", "plan_and_act")
    workflow.add_edge("plan_and_act", "generate_response")
    workflow.add_edge("generate_response", END)
    return workflow.compile()


sales_agent_graph = build_sales_agent_graph()
