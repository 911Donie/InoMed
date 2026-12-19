"""Care Pulse: tells a doctor whom to call first, and exactly why.

A transparent points list, not a prediction. The weights are a starting heuristic that a clinic should tune;
they have not been clinically validated, and the interface says so.
"""

POINTS = {
    "open_emergency": 60, "open_urgent": 45, "open_attention": 20, "possible_side_effect": 20, "not_understood": 25, "critical_retaught": 10,
    "remedy_avoid": 25, "remedy_caution": 10, "adherence_low": 20, "adherence_partial": 10, "bp_very_high": 60, "bp_high": 10, "silent": 15,
}


def score(facts: list[dict]) -> dict:
    """facts: [{code, params}] -> points per reason, capped total and a band."""
    reasons = [{**f, "points": POINTS[f["code"]]} for f in facts]
    reasons.sort(key=lambda r: -r["points"])
    total = min(100, sum(r["points"] for r in reasons))
    return {"score": total, "band": "today" if total >= 45 else "this_week" if total >= 20 else "steady", "reasons": reasons}
