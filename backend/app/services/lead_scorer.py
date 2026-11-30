from typing import Tuple

from app.models.schemas import LeadProfile, LeadTier, ScoreBreakdown


def calculate_lead_score(
    profile: LeadProfile, sentiment_score: float = 0.0, message_count: int = 0
) -> Tuple[int, LeadTier, ScoreBreakdown]:
    """Compute a deterministic 0-100 lead score with explainable point breakdown."""
    reasons = []

    # 1. Budget (max 35)
    budget = profile.budget_inr or 0
    if budget >= 50000:
        budget_pts = 35
        reasons.append(f"Strong budget (INR {budget:,}) matches Growth/Enterprise tier (+35)")
    elif budget >= 25000:
        budget_pts = 28
        reasons.append(f"Mid-range budget (INR {budget:,}) fits Starter/Growth tier (+28)")
    elif budget >= 10000:
        budget_pts = 18
        reasons.append(f"Entry budget (INR {budget:,}) fits Starter plan (+18)")
    elif budget > 0:
        budget_pts = 10
        reasons.append(f"Initial budget mentioned (INR {budget:,}) (+10)")
    else:
        budget_pts = 0

    # 2. Timeline urgency (max 25)
    timeline_raw = (profile.timeline or "").lower()
    if any(k in timeline_raw for k in ("immediate", "asap", "this week", "urgent", "today", "now", "this month")):
        timeline_pts = 25
        reasons.append(f"Urgent purchase timeline '{profile.timeline}' (+25)")
    elif any(k in timeline_raw for k in ("next month", "quarter", "1 month", "2 month", "3 month", "soon")):
        timeline_pts = 18
        reasons.append(f"Near-term timeline '{profile.timeline}' (+18)")
    elif timeline_raw:
        timeline_pts = 10
        reasons.append(f"Timeline shared '{profile.timeline}' (+10)")
    else:
        timeline_pts = 0

    # 3. Requirements clarity (max 20)
    req_raw = (profile.requirements or "").strip()
    if len(req_raw) >= 25:
        req_pts = 20
        reasons.append("Clear software requirements identified (+20)")
    elif len(req_raw) > 0:
        req_pts = 12
        reasons.append("Initial product need captured (+12)")
    else:
        req_pts = 0

    # 4. Intent & engagement (max 20)
    intent_pts = 0
    if profile.interest_level == "high":
        intent_pts += 16
        reasons.append("High buying/demo interest (+16)")
    elif profile.interest_level == "medium":
        intent_pts += 10
    elif profile.interest_level == "low":
        intent_pts += 4

    if sentiment_score > 0.2:
        intent_pts += 4
        reasons.append("Positive conversational sentiment (+4)")
    elif message_count >= 4 and intent_pts < 16:
        intent_pts += 3

    intent_pts = min(intent_pts, 20)
    total = min(budget_pts + timeline_pts + req_pts + intent_pts, 100)

    if total >= 70:
        tier: LeadTier = "Hot"
    elif total >= 40:
        tier = "Warm"
    else:
        tier = "Cold"

    breakdown = ScoreBreakdown(
        budget_points=budget_pts,
        timeline_points=timeline_pts,
        requirements_points=req_pts,
        intent_points=intent_pts,
        reasons=reasons,
    )
    return total, tier, breakdown
