"""What one prescription line asks of a patient, and how a spoken explanation compares with it.

Nothing here guesses: the expected answers come from the structured prescription.
"""
from app.care.interactions import classes_of, display_drug

SLOT_TEXT = {
    "morning": {"en": "morning", "ta": "காலை", "hi": "सुबह"},
    "afternoon": {"en": "afternoon", "ta": "மதியம்", "hi": "दोपहर"},
    "evening": {"en": "evening", "ta": "மாலை", "hi": "शाम"},
    "night": {"en": "night", "ta": "இரவு", "hi": "रात"},
}
FOOD_TEXT = {
    "after_food": {"en": "After food", "ta": "சாப்பிட்ட பிறகு", "hi": "खाने के बाद"},
    "before_food": {"en": "Before food", "ta": "சாப்பிடும் முன்", "hi": "खाने से पहले"},
    "with_food": {"en": "With food", "ta": "உணவுடன்", "hi": "खाने के साथ"},
    "empty_stomach": {"en": "On an empty stomach", "ta": "வெறும் வயிற்றில்", "hi": "खाली पेट"},
    "any": {"en": "It does not matter", "ta": "எப்போது வேண்டுமானாலும்", "hi": "कभी भी, फ़र्क नहीं पड़ता"},
}
PURPOSE_TEXT = {
    "antihypertensive": "To control blood pressure",
    "antidiabetic": "To control blood sugar",
    "statin": "To lower cholesterol",
    "infection": "To treat an infection",
    "pain": "To relieve pain or fever",
    "clots": "To prevent blood clots",
    "acidity": "To reduce stomach acid",
    "thyroid": "To balance the thyroid",
    "allergy": "To calm an allergy",
    "asthma": "To open the airways",
}
_PURPOSE_OF_CLASS = {
    "antihypertensive": "antihypertensive", "ace_inhibitor": "antihypertensive", "antidiabetic": "antidiabetic", "statin": "statin",
    "penicillin": "infection", "other_antibiotic": "infection", "nsaid": "pain", "paracetamol": "pain", "anticoagulant": "clots",
    "antiplatelet": "clots", "acidity": "acidity", "thyroid": "thyroid", "allergy": "allergy", "asthma": "asthma",
}

def _days(n: int) -> dict:
    return {"en": f"{n} days", "ta": f"{n} நாட்கள்", "hi": f"{n} दिन"}


def _low(text: str) -> str:
    return text[0].lower() + text[1:]


def is_as_needed(frequency: str) -> bool:
    f = (frequency or "").lower()
    return any(k in f for k in ("as needed", "if needed", "when needed", "prn", "sos"))


def expected_from(item, slots: list[str]) -> dict:
    """The ground truth for one prescription line. Topics that the prescription does not settle are left out."""
    expected: dict = {}
    classes = classes_of(item.medication_name)
    purpose = next((p for c, p in _PURPOSE_OF_CLASS.items() if c in classes), None)
    regular = not is_as_needed(item.frequency)
    if purpose:
        expected["purpose"] = purpose
    if regular:
        expected["timing"] = slots
    if item.food_timing and item.food_timing != "any":
        expected["food"] = item.food_timing
    if regular:
        expected["duration"] = item.duration_days
        expected["missed_dose"] = "skip"
        expected["stopping"] = "continue"
    return expected


_FOOD_ALIKE = {
    "before_food": {"before_food", "empty_stomach"},
    "empty_stomach": {"empty_stomach", "before_food"},
    "after_food": {"after_food", "with_food"},
    "with_food": {"with_food", "after_food"},
}


def compare(expected: dict, heard: dict) -> dict[str, dict]:
    """Compares the patient's own words with the prescription. Topics that were not mentioned are not judged."""
    out: dict[str, dict] = {}
    if "timing" in expected:
        want, count = expected["timing"], heard["times_per_day"]
        count_ok = count in (None, len(want))
        if heard["slots"]:
            out["timing"] = {"ok": set(heard["slots"]) == set(want) and count_ok, "said": "+".join(heard["slots"])}
        elif not count_ok:
            out["timing"] = {"ok": False, "said": f"{count}x"}
    if "food" in expected and len(heard["food"]) == 1:
        out["food"] = {"ok": heard["food"][0] in _FOOD_ALIKE[expected["food"]], "said": heard["food"][0]}
    if "duration" in expected and heard["duration_days"]:
        out["duration"] = {"ok": heard["duration_days"] == expected["duration"], "said": str(heard["duration_days"])}
    if "missed_dose" in expected and "double" in heard["dangers"]:
        out["missed_dose"] = {"ok": False, "said": "double"}
    if "stopping" in expected and "stop" in heard["dangers"]:
        out["stopping"] = {"ok": False, "said": "stop"}
    return out


def instruction_sentence(item, slots: list[str]) -> str:
    """The whole prescription line in plain English."""
    drug, expected = display_drug(item.medication_name), expected_from(item, slots)
    parts = []
    if "purpose" in expected:
        parts.append(f"{drug} is there {_low(PURPOSE_TEXT[expected['purpose']])}.")
    if "timing" in expected:
        n = len(slots)
        parts.append(f"Take {drug} {'once' if n == 1 else f'{n} times'} a day: {', '.join(slots)}.")
    if "food" in expected:
        parts.append(f"Take {drug} {_low(FOOD_TEXT[expected['food']]['en'])}.")
    if "duration" in expected:
        parts.append(f"Your doctor wrote {expected['duration']} days of {drug}. Take it for the full time.")
    return " ".join(parts)
