"""Check a strip: is the medicine in the patient's hand the one the doctor wrote?

Reading the photo is the only part an AI engine does. Whether it matches, has expired, or clashes with an allergy
is worked out here from the signed prescription, so a wrong reading can be seen and corrected by the patient.
"""
from datetime import date
import re

from app.care.remedies import check_new_medicine, display_drug, worst

# Common brand names in India and what they contain
BRANDS = {
    "stamlo": ["amlodipine"], "amlong": ["amlodipine"], "amlopres": ["amlodipine"], "amlokind": ["amlodipine"], "norvasc": ["amlodipine"],
    "telma": ["telmisartan"], "glycomet": ["metformin"], "amaryl": ["glimepiride"],
    "dolo": ["paracetamol"], "crocin": ["paracetamol"], "calpol": ["paracetamol"], "brufen": ["ibuprofen"], "combiflam": ["ibuprofen", "paracetamol"],
    "ecosprin": ["aspirin"], "lipitor": ["atorvastatin"], "thyronorm": ["levothyroxine"], "eltroxin": ["levothyroxine"],
    "augmentin": ["amoxicillin", "clavulanic acid"], "coumadin": ["warfarin"], "acitrom": ["acenocoumarol"],
}
_ALIKE = {"acetaminophen": "paracetamol", "amoxycillin": "amoxicillin", "thyroxine": "levothyroxine", "glyburide": "glibenclamide"}
_SALT = re.compile(r"\b(besylate|besilate|hydrochloride|hcl|sodium|potassium|maleate|tartrate|succinate|trihydrate|ip|bp|usp|tablets?|capsules?)\b", re.IGNORECASE)
_FILLER = {"tablet", "tablets", "tab", "tabs", "capsule", "capsules", "cap", "caps", "ip", "bp", "usp", "strip", "demo"}
_STRENGTH = re.compile(r"(\d+(?:\.\d+)?)\s*(mcg|mg|g)\b", re.IGNORECASE)


def _plain(name: str) -> str:
    """Ingredient without salt, strength or brackets: 'Amlodipine Besylate IP 5 mg' becomes 'amlodipine'."""
    base = _STRENGTH.sub(" ", display_drug(name))
    cut = re.sub(r"\s+", " ", _SALT.sub(" ", base)).strip().lower() or base.strip().lower()
    return _ALIKE.get(cut, cut)


def ingredients_from(name: str) -> list[str]:
    """Best guess from a typed name: a known brand, or the name itself split at + and commas."""
    for word in re.findall(r"[a-z]+", name.lower()):
        if word in BRANDS:
            return BRANDS[word]
    return [p for p in (re.sub(r"\s*\d+$", "", _plain(x)) for x in re.split(r"\+|,|/| and ", name)) if p]


def may_hold_more(name: str) -> bool:
    """Letters after a brand usually mean a second medicine or a slow-release form: Telma AM, Telma H, Glycomet SR."""
    words = re.findall(r"[a-z]+", re.sub(r"(?<=\d)\s*(mcg|mg|g)\b", " ", name.lower()))
    known = next((w for w in words if w in BRANDS), None)
    return known is not None and any(w != known and w not in _FILLER for w in words)


def _strength_on_strip(name: str, strength: str | None, written: list[float], dosage: str) -> list[float]:
    """What is printed, or the number in the name. A bare number has no unit, so it borrows the prescribed one."""
    found = strength_mg(strength) or strength_mg(name)
    if found:
        return found
    bare = re.search(r"(\d+(?:\.\d+)?)\s*$", strength or "") or re.search(r"[a-z]\D*?(\d+(?:\.\d+)?)\s*$", name.lower())
    unit = _STRENGTH.search(dosage)
    return strength_mg(f"{bare.group(1)} {unit.group(2)}") if bare and unit and len(written) == 1 else []


def _prescribed_ingredients(name: str) -> set[str]:
    return set(ingredients_from(display_drug(name)))


def strength_mg(text: str | None) -> list[float]:
    factor = {"mcg": 0.001, "mg": 1, "g": 1000}
    return sorted(round(float(number) * factor[unit.lower()], 4) for number, unit in _STRENGTH.findall(text or ""))


def judge(
    *, name: str, ingredients: list[str], strength: str | None, expiry: tuple[int, int] | None,
    medicines: list[dict], allergies: list[str], remedies: list[str], today: date,
) -> dict:
    """expiry is (month, year). verdict: allergy | expired | not_yours | extra_ingredient | may_hold_more | other_strength | strength_unknown | match"""
    inside = list(dict.fromkeys(p for p in map(_plain, ingredients) if p)) or ingredients_from(name)
    matched = [m for m in medicines if _prescribed_ingredients(m["name"]) & set(inside)]
    others = [m["name"] for m in medicines if m not in matched]
    flags, seen = [], set()
    for one in inside:
        for f in check_new_medicine(one, strength or "", others, allergies, remedies):
            if (f["kind"], f["against"]) not in seen:
                seen.add((f["kind"], f["against"]))
                flags.append(f)

    written = strength_mg(matched[0]["dosage"]) if matched else []
    on_strip = _strength_on_strip(name, strength, written, matched[0]["dosage"]) if matched else strength_mg(strength) or strength_mg(name)
    expired = bool(expiry) and (expiry[1], expiry[0]) < (today.year, today.month)  # usable to the end of the printed month
    if any(f["kind"] == "allergy" for f in flags):
        verdict = "allergy"
    elif expired:
        verdict = "expired"
    elif not matched:
        verdict = "not_yours"
    elif set(inside) - set().union(*(_prescribed_ingredients(m["name"]) for m in matched)):
        verdict = "extra_ingredient"
    elif not ingredients and may_hold_more(name):
        verdict = "may_hold_more"
    elif not on_strip or not written:
        verdict = "strength_unknown"  # never say "this is it" about something that was not compared
    else:
        verdict = "match" if on_strip == written else "other_strength"
    return {
        "verdict": verdict,
        "ingredients": inside,
        "strength_known": bool(on_strip),
        "expiry_known": bool(expiry),
        "prescribed": {"medicine": display_drug(matched[0]["name"]), "dosage": matched[0]["dosage"]} if matched else None,
        "flags": flags,
        "severity": worst(flags),
    }
