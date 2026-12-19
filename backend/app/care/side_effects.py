"""Side-effect detective: lines up symptom onset with medicine start dates.

It pre-fills the two questions of the Naranjo scale that the record can answer and leaves the other eight to the
doctor. It never claims causation, and the patient is always told not to stop the medicine alone.

Naranjo scale: https://ncbi.nlm.nih.gov/books/NBK548069/bin/Naranjoassessment.pdf
"""
from datetime import timedelta

from app.care.language import SYMPTOMS, find_symptoms
from app.care.interactions import display_drug

# (key, yes, no, unknown)
NARANJO = [
    ("previous_reports", 1, 0, 0),
    ("after_drug", 2, -1, 0),
    ("improved_on_stopping", 1, 0, 0),
    ("returned_on_restart", 2, -1, 0),
    ("other_causes", -1, 2, 0),
    ("placebo", -1, 1, 0),
    ("toxic_level", 1, 0, 0),
    ("dose_related", 1, 0, 0),
    ("similar_before", 1, 0, 0),
    ("objective_evidence", 1, 0, 0),
]

# Adverse reactions from a published label, used in addition to what the doctor wrote on the prescription
LABEL_EFFECTS = {
    "amlodipine": {"effects": {"swelling", "dizziness", "flushing", "palpitations", "fatigue", "nausea", "stomach_pain"}, "source": {"title": "Norvasc (amlodipine) prescribing information", "url": "https://www.drugs.com/pro/norvasc.html"}},
}


def naranjo_band(score: int) -> str:
    return "definite" if score >= 9 else "probable" if score >= 5 else "possible" if score >= 1 else "doubtful"


def find_links(medicines: list[dict], symptoms: list[dict], *, within_days: int = 90) -> list[dict]:
    """medicines: {id, name, start, side_effects}; symptoms: {id, text, onset, severity, created_at, status}."""
    links = []
    for s in symptoms:
        keys = find_symptoms(s["text"])
        for med in medicines:
            label = next((v for stem, v in LABEL_EFFECTS.items() if stem in med["name"].lower()), None)
            by_doctor = set(find_symptoms(med["side_effects"] or ""))
            for key in keys:
                listed_by = [src for src, hit in (("doctor", key in by_doctor), ("label", bool(label) and key in label["effects"])) if hit]
                if not listed_by:
                    continue
                if s["onset"] > med["start"] + timedelta(days=within_days):
                    continue
                earlier = any(key in find_symptoms(o["text"]) and o["onset"] < med["start"] for o in symptoms)
                after = s["onset"] >= med["start"] and not earlier
                answers = {"previous_reports": "yes", "after_drug": "yes" if after else "no"}
                score = sum(yes if answers.get(k) == "yes" else no if answers.get(k) == "no" else unk for k, yes, no, unk in NARANJO)
                if score < 1:
                    continue
                links.append({
                    "symptom_log_id": s["id"],
                    "symptom_key": key,
                    "symptom": SYMPTOMS[key]["label"],
                    "reported_as": s["text"],
                    "severity": s["severity"],
                    "status": s["status"],
                    "medicine": display_drug(med["name"]),
                    "prescription_item_id": med["id"],
                    "started": med["start"].isoformat(),
                    "onset": s["onset"].isoformat(),
                    "days_after_start": (s["onset"] - med["start"]).days,
                    "listed_by": listed_by,
                    "source": label["source"] if "label" in listed_by else None,
                    "naranjo": {"answers": answers, "score": score, "band": naranjo_band(score), "items": [{"key": k, "yes": y, "no": n, "unknown": u} for k, y, n, u in NARANJO]},
                })
    links.sort(key=lambda x: (x["status"] != "open", -x["severity"], x["onset"]))
    seen, unique = set(), []
    for link in links:
        pair = (link["symptom_key"], link["prescription_item_id"])
        if pair not in seen:
            seen.add(pair)
            unique.append(link)
    return unique
