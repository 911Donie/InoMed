"""Explainable, rule-based symptom triage for the MediBridge symptom tracker.

This is NOT a diagnosis. It decides how quickly the care team should look at a patient-reported symptom,
and always tells the patient why. Every rule that fires is returned in `reasons`.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import re

from sqlalchemy.orm import Session

from app.models.features import SymptomLog

LEVELS = ["routine", "attention", "urgent", "emergency"]

_RED_FLAGS = [
    r"chest pain", r"pressure in (my )?chest", r"shortness of breath", r"can'?t breathe", r"difficulty breathing",
    r"slurred speech", r"face drooping", r"one[- ]sided weakness", r"severe bleeding", r"unconscious", r"faint(ed|ing)",
    r"seizure", r"fits?\b", r"coughing (up )?blood", r"blood in (vomit|stool)", r"stiff neck", r"confus(ed|ion)",
    r"suicid", r"self[- ]harm", r"bluish lips",
    r"மார்பு வலி", r"மூச்சுத் திணறல்", r"மயக்கம்",
    r"सीने में दर्द", r"सांस (लेने में )?(तकलीफ|दिक्कत)", r"बेहोश",
]

ADVICE = {
    "emergency": {
        "en": "This may be an emergency. Call 108 / 112 or go to the nearest emergency department now. Do not wait for an online reply.",
        "ta": "இது அவசர நிலையாக இருக்கலாம். உடனே 108 / 112 ஐ அழைக்கவும் அல்லது அருகிலுள்ள அவசர சிகிச்சை பிரிவுக்குச் செல்லவும்.",
        "hi": "यह आपात स्थिति हो सकती है। तुरंत 108 / 112 पर कॉल करें या नज़दीकी आपातकालीन विभाग जाएँ। ऑनलाइन जवाब का इंतज़ार न करें।",
    },
    "urgent": {
        "en": "Your doctor has been alerted and should review this soon. If symptoms get worse, visit a hospital in person.",
        "ta": "உங்கள் மருத்துவருக்கு அறிவிக்கப்பட்டுள்ளது. அறிகுறிகள் மோசமானால் நேரில் மருத்துவமனைக்குச் செல்லவும்.",
        "hi": "आपके डॉक्टर को सूचित कर दिया गया है और वे जल्द देखेंगे। लक्षण बिगड़ें तो अस्पताल जाएँ।",
    },
    "attention": {
        "en": "Your doctor has been notified. Keep logging how you feel; rest, drink fluids, and note any new symptoms.",
        "ta": "உங்கள் மருத்துவருக்கு தெரிவிக்கப்பட்டது. ஓய்வு எடுத்து, நீர் அருந்தி, அறிகுறிகளை தொடர்ந்து பதிவு செய்யவும்.",
        "hi": "आपके डॉक्टर को सूचना दी गई है। आराम करें, पानी पिएँ और अपने लक्षण दर्ज करते रहें।",
    },
    "routine": {
        "en": "Logged. Mild symptoms often settle with rest and fluids. Log again if it changes or lasts more than 3 days.",
        "ta": "பதிவு செய்யப்பட்டது. ஓய்வு மற்றும் நீர் அருந்துதல் உதவும். 3 நாட்களுக்கு மேல் நீடித்தால் மீண்டும் பதிவு செய்யவும்.",
        "hi": "दर्ज हो गया। हल्के लक्षण आराम और पानी से ठीक हो जाते हैं। 3 दिन से ज़्यादा रहें तो फिर दर्ज करें।",
    },
}


@dataclass
class TriageResult:
    level: str
    reasons: list[str] = field(default_factory=list)

    def raise_to(self, level: str, reason: str) -> None:
        if LEVELS.index(level) > LEVELS.index(self.level):
            self.level = level
        self.reasons.append(reason)

    @property
    def notify_doctor(self) -> bool:
        return LEVELS.index(self.level) >= LEVELS.index("attention")


def _normalise(symptom: str) -> str:
    return re.sub(r"\s+", " ", symptom.strip().lower())


def triage_symptom(
    db: Session,
    *,
    patient_id,
    symptom: str,
    severity: int,
    temperature_c: float | None,
    notes: str | None,
    now: datetime | None = None,
) -> TriageResult:
    now = now or datetime.now(timezone.utc)
    result = TriageResult(level="routine")
    text = f"{symptom} {notes or ''}".lower()

    for pat in _RED_FLAGS:
        if re.search(pat, text):
            result.raise_to("emergency", f"Red-flag symptom mentioned (matches '{pat.replace(chr(92), '')}').")
            break

    if severity >= 8:
        result.raise_to("urgent", f"Severity rated {severity}/10 (8 or above).")
    elif severity >= 5:
        result.raise_to("attention", f"Severity rated {severity}/10 (5 or above).")

    if temperature_c is not None:
        if temperature_c >= 40.0:
            result.raise_to("urgent", f"Very high temperature {temperature_c:.1f} °C (40 °C or above).")
        elif temperature_c >= 38.0:
            result.raise_to("attention", f"Fever {temperature_c:.1f} °C (38 °C or above).")
        elif temperature_c < 35.0:
            result.raise_to("urgent", f"Low body temperature {temperature_c:.1f} °C (below 35 °C).")

    # History-based rules: same symptom within the last 7 days
    key = _normalise(symptom)
    window_start = now - timedelta(days=7)
    history = [
        h
        for h in db.query(SymptomLog)
        .filter(SymptomLog.patient_id == patient_id, SymptomLog.created_at >= window_start)
        .order_by(SymptomLog.created_at)
        .all()
        if _normalise(h.symptom) == key
    ]
    if history:
        days = {h.created_at.date() for h in history} | {now.date()}
        if len(days) >= 3:
            result.raise_to("attention", f"'{symptom}' has been reported on {len(days)} different days this week (persistent).")
        if severity - history[0].severity >= 2 and len(history) >= 1:
            target = "urgent" if result.level == "attention" and severity >= 6 else "attention"
            result.raise_to(target, f"Getting worse: severity rose from {history[0].severity} to {severity} within 7 days.")

    if not result.reasons:
        result.reasons.append("Mild symptom with no warning signs; no doctor alert needed.")
    return result
