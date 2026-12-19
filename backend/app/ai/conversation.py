"""Conversational layer of the patient assistant.

Answers from the patient's own record (today's doses, a named medicine, their doctor, request status,
adherence, vitals, symptoms), keeps short-term context between turns (e.g. "what are its side effects?"
after asking about a medicine) and proposes follow-up questions that fit the patient's current state.
Nothing here diagnoses or changes treatment; it only reads what doctors recorded.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import random
import re
from typing import Any

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models.clinical import Appointment, Diagnosis, Prescription, VitalMeasurement
from app.models.features import CareRequest, MedicationDoseLog, SymptomLog
from app.models.organization import Doctor, Patient
from app.models.user import User
from app.ai import knowledge as kb

SLOTS = ["morning", "afternoon", "evening", "night"]
SLOT_NAMES = {
    "morning": {"en": "morning", "ta": "காலை", "hi": "सुबह"},
    "afternoon": {"en": "afternoon (after lunch)", "ta": "மதியம் (மதிய உணவுக்குப் பின்)", "hi": "दोपहर (लंच के बाद)"},
    "evening": {"en": "evening", "ta": "மாலை", "hi": "शाम"},
    "night": {"en": "night (after dinner)", "ta": "இரவு (இரவு உணவுக்குப் பின்)", "hi": "रात (डिनर के बाद)"},
}
FOOD = {
    "before_food": {"en": "before food", "ta": "உணவுக்கு முன்", "hi": "खाने से पहले"},
    "after_food": {"en": "after food", "ta": "உணவுக்குப் பின்", "hi": "खाने के बाद"},
    "with_food": {"en": "with food", "ta": "உணவுடன்", "hi": "खाने के साथ"},
    "empty_stomach": {"en": "on an empty stomach", "ta": "வெறும் வயிற்றில்", "hi": "खाली पेट"},
}


def _l(language: str, en: str, ta: str, hi: str) -> str:
    return {"ta": ta, "hi": hi}.get(language, en)


def _pick(language: str, options: list[tuple[str, str, str]]) -> str:
    en, ta, hi = random.choice(options)
    return _l(language, en, ta, hi)


def _slot_now(local_now: datetime) -> str:
    h = local_now.hour
    if h < 11:
        return "morning"
    if h < 16:
        return "afternoon"
    if h < 20:
        return "evening"
    return "night"


# ---------------------------------------------------------------------
# Patterns (English + Tamil + Hindi)
# ---------------------------------------------------------------------

P_GREETING = r"^\s*(hi+|hello+|hey+|hai|good (morning|afternoon|evening)|namaste|namaskar|vanakkam|வணக்கம்|नमस्ते|नमस्कार|हैलो)\b"
P_THANKS = r"\b(thanks?|thank you|thx|great|ok(ay)?|cool|got it|நன்றி|धन्यवाद|शुक्रिया)\b"
P_BYE = r"\b(bye|goodbye|see you|good night|போய் வருகிறேன்|விடைபெறுகிறேன்|अलविदा|बाय)\b"
P_HELP = r"\b(help|what can you do|how can you help|who are you|what do you do)\b|உதவி|मदद"
P_DOSES_TODAY = (
    r"\b(today'?s?|now|next|remaining|left|pending|did i take|have i taken|should i take|what to take|which (medicine|tablet|pill))\b"
    r".*\b(dose|doses|medicine|medicines|medication|tablet|tablets|pill|pills)?\b"
    r"|இன்றைய மருந்து|இப்போது.*மருந்து|आज की दवा|अभी.*दवा|कौन सी दवा"
)
P_MY_DOCTOR = r"\b(my doctor|my doctors|who is my doctor|care team|doctor request|my request|request status|accepted)\b|என் மருத்துவர்|मेरे डॉक्टर|मेरा डॉक्टर"
P_ADHERENCE = (
    r"\b(adherence|consistent|consistency|have i missed|missed (any|many|doses)|how (am i|have i been) doing|consumption report|my report card|streak)\b"
    r"|தவறவிட்ட|சீராக|छूटी|छूट गई|नियमित"
)
P_VITALS = r"\b(my (bp|blood pressure|sugar|glucose|vitals|weight|pulse)|latest (bp|reading|vitals))\b|என் இரத்த அழுத்த|मेरा बीपी|मेरा शुगर"
P_REPORTS = r"\b(my (latest |last |recent |new )?(lab |blood |test )?(report|reports|results?|tests?)|(latest|last|recent) (lab |blood )?(report|test|result)s?|lab reports?|test results?|blood reports?|what do my (reports|results) (say|show)|reports? (say|says|show|shows|mean))\b|என் அறிக்கை|मेरी रिपोर्ट|रिपोर्ट"
P_SYMPTOMS = r"\b(my symptoms|symptom history|what did i (report|log))\b|என் அறிகுறி|मेरे लक्षण"
P_DIAGNOSIS = r"\b(my (diagnosis|diagnoses|condition|conditions|disease)|what (do i have|is wrong with me)|why (am i|was i) prescribed)\b|என் நோய்|मेरी बीमारी"
P_MED_FOLLOWUP = (
    r"\b(side[- ]?effects?|precautions?|what is it for|what's it for|why (do|should) i take|when (do|should) i take|"
    r"how (do|should) i take|before or after food|with food|how long|purpose|it|this one|that one)\b"
    r"|பக்க விளைவு|எப்போது சாப்பிட|साइड इफेक्ट|कब लेनी|कब लूं|किस लिए"
)


# ---------------------------------------------------------------------
# Record helpers
# ---------------------------------------------------------------------


def _tz_of(local_now: datetime) -> int:
    """Recover the browser's getTimezoneOffset() from the shifted 'local now'."""
    return round((datetime.now(timezone.utc) - local_now).total_seconds() / 60)


def _active_items(db: Session, patient: Patient, local_now: datetime) -> list[tuple[Prescription, Any]]:
    from app.api.features import course_start

    day = local_now.date()
    tz = _tz_of(local_now)
    rxs = db.query(Prescription).filter(Prescription.patient_id == patient.id, Prescription.status == "active").all()
    out = []
    for rx in rxs:
        start = course_start(rx, tz)
        if rx.valid_until and day > rx.valid_until:
            continue
        for it in rx.items:
            if start <= day <= start + timedelta(days=it.duration_days - 1):
                out.append((rx, it))
    return out


def _find_medicine(text: str, items: list) -> Any | None:
    t = text.lower()
    best = None
    for it in items:
        name = it.medication_name.lower().strip()
        first = re.split(r"[\s\-]+", name)[0]
        if name in t or (len(first) >= 4 and re.search(rf"\b{re.escape(first)}", t)):
            if best is None or len(name) > len(best.medication_name):
                best = it
    return best


def _doctor_name(db: Session, doctor_id) -> str | None:
    d = db.get(Doctor, doctor_id) if doctor_id else None
    u = db.get(User, d.user_id) if d else None
    return u.full_name if u else None


def _care_team(db: Session, patient: Patient) -> list[str]:
    from app.models.relationship import DoctorPatientRelationship

    rels = (
        db.query(DoctorPatientRelationship)
        .filter(DoctorPatientRelationship.patient_id == patient.id, DoctorPatientRelationship.status == "active")
        .all()
    )
    names = []
    for r in rels:
        n = _doctor_name(db, r.doctor_id)
        if n and n not in names:
            names.append(n)
    return names


# ---------------------------------------------------------------------
# Intent handlers
# ---------------------------------------------------------------------


def _doses_today(db: Session, patient: Patient, language: str, local_now: datetime) -> tuple[str, list[str]]:
    day = local_now.date()
    pairs = _active_items(db, patient, local_now)
    if not pairs:
        return (
            _l(language,
               "You have no medicines scheduled today. When your doctor writes a prescription, the doses will appear in My Medicines.",
               "இன்று உங்களுக்கு திட்டமிடப்பட்ட மருந்து இல்லை. மருத்துவர் மருந்துச்சீட்டு எழுதியவுடன் 'என் மருந்துகள்' பக்கத்தில் தெரியும்.",
               "आज आपकी कोई दवा तय नहीं है। डॉक्टर पर्चा लिखेंगे तो खुराकें 'मेरी दवाइयाँ' में दिखेंगी।"),
            [],
        )
    from app.api.features import derive_slots

    logs = {
        (l.prescription_item_id, l.slot): l.status
        for l in db.query(MedicationDoseLog).filter(
            MedicationDoseLog.patient_id == patient.id, MedicationDoseLog.dose_date == day
        )
    }
    now_slot = _slot_now(local_now)
    now_idx = SLOTS.index(now_slot)
    due_now, later, done, overdue = [], [], [], []
    for _, it in pairs:
        for s in derive_slots(it.frequency, it.timing_slots):
            label = f"{it.medication_name} {it.dosage} — {SLOT_NAMES[s][language if language in ('ta', 'hi') else 'en']}"
            food = FOOD.get(it.food_timing or "", {}).get(language)
            if food:
                label += f", {food}"
            st = logs.get((it.id, s))
            if st == "taken":
                done.append(label)
            elif SLOTS.index(s) < now_idx:
                overdue.append(label)
            elif s == now_slot:
                due_now.append(label)
            else:
                later.append(label)
    parts = []
    total = len(done) + len(overdue) + len(due_now) + len(later)
    parts.append(_l(language, f"Today: {len(done)} of {total} doses ticked.", f"இன்று: {total} மருந்தளவுகளில் {len(done)} குறிக்கப்பட்டுள்ளன.", f"आज: {total} में से {len(done)} खुराक पर टिक लगा है।"))
    if due_now:
        parts.append(_l(language, "Take now:", "இப்போது எடுக்க வேண்டியவை:", "अभी लेनी है:") + "\n" + "\n".join(f"• {x}" for x in due_now))
    if overdue:
        parts.append(_l(language, "Not ticked yet from earlier today:", "இன்று முன்பு குறிக்கப்படாதவை:", "आज पहले की, जिन पर टिक नहीं लगा:") + "\n" + "\n".join(f"• {x}" for x in overdue))
    if later:
        parts.append(_l(language, "Later today:", "இன்று பின்னர்:", "आज बाद में:") + "\n" + "\n".join(f"• {x}" for x in later))
    if not due_now and not overdue and not later:
        parts.append(_pick(language, [
            ("All of today's doses are ticked. Well done!", "இன்றைய அனைத்து மருந்தளவுகளும் குறிக்கப்பட்டுள்ளன. அருமை!", "आज की सभी खुराकों पर टिक लग गया है। बहुत बढ़िया!"),
            ("You're all done for today — every dose is ticked.", "இன்றைக்கு எல்லாம் முடிந்தது — ஒவ்வொரு மருந்தளவும் குறிக்கப்பட்டது.", "आज का सब हो गया — हर खुराक पर टिक लगा है।"),
        ]))
    elif overdue:
        parts.append(_l(language,
                        "If you already took them, tick them in My Medicines. Don't double a missed dose without asking your doctor.",
                        "ஏற்கெனவே எடுத்திருந்தால் 'என் மருந்துகள்' பக்கத்தில் குறியிடுங்கள். தவறிய அளவை மருத்துவரிடம் கேட்காமல் இரட்டிப்பாக்க வேண்டாம்.",
                        "अगर ले चुके हैं तो 'मेरी दवाइयाँ' में टिक करें। छूटी खुराक डॉक्टर से पूछे बिना दोगुनी न लें।"))
    return "\n\n".join(parts), [it.medication_name for _, it in pairs]


def _medicine_detail(db: Session, patient: Patient, it, language: str, local_now: datetime) -> str:
    from app.api.features import derive_slots

    slots = derive_slots(it.frequency, it.timing_slots)
    when = ", ".join(SLOT_NAMES[s][language if language in ("ta", "hi") else "en"] for s in slots)
    food = FOOD.get(it.food_timing or "", {}).get(language)
    lines = [f"{it.medication_name} {it.dosage}"]
    lines.append(_l(language, f"When: {when}", f"எப்போது: {when}", f"कब: {when}") + (f" ({food})" if food else ""))
    lines.append(_l(language, f"For {it.duration_days} days", f"{it.duration_days} நாட்களுக்கு", f"{it.duration_days} दिन तक"))
    if it.purpose:
        lines.append(_l(language, f"What it's for: {it.purpose}", f"எதற்காக: {it.purpose}", f"किस लिए: {it.purpose}"))
    if it.side_effects:
        lines.append(_l(language, f"Possible side effects: {it.side_effects}", f"பக்க விளைவுகள்: {it.side_effects}", f"संभावित साइड इफेक्ट: {it.side_effects}"))
    if it.precautions:
        lines.append(_l(language, f"Precautions: {it.precautions}", f"முன்னெச்சரிக்கைகள்: {it.precautions}", f"सावधानियाँ: {it.precautions}"))
    if it.special_instructions:
        lines.append(_l(language, f"Doctor's note: {it.special_instructions}", f"மருத்துவர் குறிப்பு: {it.special_instructions}", f"डॉक्टर का नोट: {it.special_instructions}"))
    taken = {
        l.slot
        for l in db.query(MedicationDoseLog).filter(
            MedicationDoseLog.prescription_item_id == it.id,
            MedicationDoseLog.dose_date == local_now.date(),
            MedicationDoseLog.status == "taken",
        )
    }
    lines.append(_l(language, f"Ticked today: {len(taken)} of {len(slots)}", f"இன்று குறிக்கப்பட்டவை: {len(slots)}-இல் {len(taken)}", f"आज टिक: {len(slots)} में से {len(taken)}"))
    if not it.side_effects and not it.precautions and not it.purpose:
        lines.append(_l(language,
                        "Your doctor hasn't added more details for this medicine. Ask them at your next visit.",
                        "இந்த மருந்துக்கு மருத்துவர் கூடுதல் விவரங்கள் சேர்க்கவில்லை. அடுத்த சந்திப்பில் கேளுங்கள்.",
                        "डॉक्टर ने इस दवा की और जानकारी नहीं जोड़ी है। अगली विज़िट पर पूछें।"))
    return "\n".join(lines)


_FOCUS = ("food", "alcohol", "pregnancy", "missed_dose", "side_effects", "how_to_take")


def _medicine_focus(db: Session, patient: Patient, it, question: str, language: str, local_now: datetime) -> str | None:
    """Answer the specific thing asked about one of the patient's medicines (with milk? alcohol? missed dose?)."""
    from app.api.features import derive_slots

    aspects = [a for a in kb.detect_aspects(question) if a in _FOCUS]
    if not aspects:
        return None
    ref = next(iter(kb.find_topics(f"{it.medication_name} {question}", kinds=("medicine",))), None)
    slots = derive_slots(it.frequency, it.timing_slots)
    when = ", ".join(SLOT_NAMES[s][language if language in ("ta", "hi") else "en"] for s in slots)
    food = FOOD.get(it.food_timing or "", {}).get(language)
    lines = [f"{it.medication_name} {it.dosage}"]
    for a in aspects[:2]:
        if a == "side_effects":
            if it.side_effects:
                lines.append(_l(language, f"Your doctor noted: {it.side_effects}", f"மருத்துவர் குறிப்பு: {it.side_effects}", f"डॉक्टर ने लिखा: {it.side_effects}"))
            if ref and ref.get("side_effects"):
                lines.append(_l(language, "In general: ", "பொதுவாக: ", "आम तौर पर: ") + ref["side_effects"])
        elif a == "food":
            if food:
                lines.append(_l(language, f"Your doctor said: take it {food.lower()}.", f"மருத்துவர் கூறியது: {food}.", f"डॉक्टर ने कहा: {food}।"))
            if ref and ref.get("food"):
                lines.append(ref["food"])
        elif a == "how_to_take":
            lines.append(_l(language, f"Your doctor's timing: {when}", f"மருத்துவர் நேரம்: {when}", f"डॉक्टर का समय: {when}") + (f" ({food})" if food else "") + ".")
            if ref and ref.get("how_to_take"):
                lines.append(ref["how_to_take"])
        elif ref and ref.get(a):
            lines.append(ref[a])
    if len(lines) == 1:
        return None
    if it.precautions and "side_effects" not in aspects:
        lines.append(_l(language, f"Doctor's precaution: {it.precautions}", f"மருத்துவர் முன்னெச்சரிக்கை: {it.precautions}", f"डॉक्टर की सावधानी: {it.precautions}"))
    if "how_to_take" not in aspects:
        lines.append(_l(language, f"Your schedule: {when}", f"உங்கள் அட்டவணை: {when}", f"आपका समय: {when}") + (f" ({food})" if food else "") + ".")
    lines.append(_l(language, "If anything feels wrong, ask your doctor before changing how you take it.",
                    "ஏதாவது சரியில்லை என்றால், மாற்றுவதற்கு முன் மருத்துவரிடம் கேளுங்கள்.",
                    "कुछ ठीक न लगे तो बदलाव से पहले डॉक्टर से पूछें।"))
    return "\n".join(lines)


def _my_reports(db: Session, patient: Patient, language: str) -> str:
    from app.ai.reports import patient_report_brief

    reports = patient_report_brief(db, patient)
    if not reports:
        return _l(language,
                  "You haven't uploaded any reports yet. Add lab reports on 'Reports & Documents' — your doctor sees them in their review.",
                  "நீங்கள் இன்னும் அறிக்கைகளைப் பதிவேற்றவில்லை. 'அறிக்கைகள் & ஆவணங்கள்' பக்கத்தில் சேர்க்கவும் — மருத்துவர் அவற்றைப் பார்ப்பார்.",
                  "आपने अभी कोई रिपोर्ट अपलोड नहीं की है। 'रिपोर्ट और दस्तावेज़' पर जोड़ें — डॉक्टर उन्हें देखेंगे।")
    lines = []
    for r in reports[:3]:
        lines.append(f"{r['title']} ({r['date']})")
        abnormal = [f for f in r["findings"] if f["status"] != "normal"]
        if abnormal:
            for f in abnormal[:4]:
                if f["status"] == "positive":
                    lines.append(_l(language, f"• {f['test']}: positive", f"• {f['test']}: பாசிட்டிவ்", f"• {f['test']}: पॉज़िटिव"))
                else:
                    word = {"high": ("high", "அதிகம்", "ज़्यादा"), "low": ("low", "குறைவு", "कम")}[f["status"]]
                    lines.append(f"• {f['test']}: {f['value']:g} {f['unit']} — " + _l(language, *word) + f" (ref {f['reference']})")
        elif r["findings"]:
            lines.append(_l(language, f"• {len(r['findings'])} value(s) read — all within the normal range", f"• {len(r['findings'])} மதிப்புகள் — அனைத்தும் சாதாரணம்", f"• {len(r['findings'])} मान — सभी सामान्य"))
        elif r["status"] == "image":
            lines.append(_l(language, "• Photo/scan — your doctor will read it", "• படம் — மருத்துவர் படிப்பார்", "• फ़ोटो/स्कैन — डॉक्टर पढ़ेंगे"))
        else:
            lines.append(_l(language, "• No lab values could be read automatically", "• மதிப்புகளைத் தானாகப் படிக்க முடியவில்லை", "• मान अपने-आप नहीं पढ़े जा सके"))
    lines.append(_l(language,
                    "Your doctor reviews these with you — values outside the range aren't always a problem. Ask me what any test means.",
                    "இவற்றை மருத்துவர் உங்களுடன் பார்ப்பார். எந்த பரிசோதனையின் பொருளையும் என்னிடம் கேளுங்கள்.",
                    "डॉक्टर इन्हें आपके साथ देखेंगे — सीमा से बाहर हर मान समस्या नहीं होता। किसी भी टेस्ट का मतलब मुझसे पूछें।"))
    return "\n".join(lines)


def _my_doctor(db: Session, patient: Patient, language: str) -> str:
    team = _care_team(db, patient)
    req = db.query(CareRequest).filter(CareRequest.patient_id == patient.id).order_by(desc(CareRequest.created_at)).first()
    parts = []
    if team:
        names = ", ".join(f"Dr. {n}" if not n.lower().startswith("dr") else n for n in team)
        parts.append(_l(language, f"Your doctor: {names}.", f"உங்கள் மருத்துவர்: {names}.", f"आपके डॉक्टर: {names}।"))
    if req and req.status == "pending":
        n = _doctor_name(db, req.doctor_id) or "the doctor"
        parts.append(_l(language,
                        f"Your request to {n} is waiting for their answer. You'll get a notification when they accept or decline.",
                        f"{n} அவர்களுக்கான உங்கள் கோரிக்கை பதிலுக்காகக் காத்திருக்கிறது. ஏற்றால் அல்லது மறுத்தால் அறிவிப்பு வரும்.",
                        f"{n} को भेजा आपका अनुरोध जवाब का इंतज़ार कर रहा है। स्वीकार या अस्वीकार होने पर सूचना मिलेगी।"))
    elif req and req.status == "declined" and not team:
        parts.append(_l(language,
                        "Your last request was declined. Open 'Find a Doctor' to choose someone else.",
                        "உங்கள் கடைசி கோரிக்கை மறுக்கப்பட்டது. வேறு மருத்துவரைத் தேர்வு செய்ய 'மருத்துவரைத் தேடு' திறக்கவும்.",
                        "आपका पिछला अनुरोध अस्वीकार हुआ। दूसरा डॉक्टर चुनने के लिए 'डॉक्टर खोजें' खोलें।"))
    if req and req.status == "accepted" and req.first_appointment_id:
        appt = db.get(Appointment, req.first_appointment_id)
        if appt and appt.status == "scheduled":
            when = appt.scheduled_start.strftime("%d %b %Y, %H:%M UTC")
            where = req.visit_location or ""
            parts.append(_l(language, f"First visit (in person): {when} at {where}.", f"முதல் சந்திப்பு (நேரில்): {when}, {where}.", f"पहली विज़िट (क्लिनिक में): {when}, {where}।"))
    if not parts:
        parts.append(_l(language,
                        "You haven't chosen a doctor yet. Open 'Find a Doctor', describe what you need, and pick the doctor who suits you best.",
                        "நீங்கள் இன்னும் மருத்துவரைத் தேர்வு செய்யவில்லை. 'மருத்துவரைத் தேடு' திறந்து உங்கள் தேவையை எழுதி பொருத்தமான மருத்துவரைத் தேர்ந்தெடுக்கவும்.",
                        "आपने अभी डॉक्टर नहीं चुना है। 'डॉक्टर खोजें' खोलें, अपनी ज़रूरत लिखें और सबसे उपयुक्त डॉक्टर चुनें।"))
    return "\n".join(parts)


def _adherence(db: Session, patient: Patient, language: str, local_now: datetime) -> str:
    from app.api.features import _items_in_force, derive_slots

    today = local_now.date()
    first = today - timedelta(days=6)
    spans = _items_in_force(db, patient.id, first, today - timedelta(days=1), _tz_of(local_now))
    if not spans:
        return _l(language,
                  "There's no finished medicine day to score yet. Tick your doses in My Medicines and I'll keep track.",
                  "மதிப்பிட இன்னும் முடிந்த மருந்து நாள் இல்லை. 'என் மருந்துகள்' பக்கத்தில் குறியிடுங்கள்.",
                  "अभी आँकने के लिए कोई पूरा दिन नहीं है। 'मेरी दवाइयाँ' में खुराकों पर टिक करते रहें।")
    ids = [it.id for _, it, _, _ in spans]
    taken = {
        (l.prescription_item_id, l.dose_date, l.slot)
        for l in db.query(MedicationDoseLog).filter(
            MedicationDoseLog.prescription_item_id.in_(ids), MedicationDoseLog.status == "taken",
            MedicationDoseLog.dose_date >= first,
        )
    }
    expected = got = 0
    missed_by_med: dict[str, int] = {}
    for offset in range(1, 7):
        day = today - timedelta(days=offset)
        for _, it, s, e in spans:
            if s <= day <= e:
                for slot in derive_slots(it.frequency, it.timing_slots):
                    expected += 1
                    if (it.id, day, slot) in taken:
                        got += 1
                    else:
                        missed_by_med[it.medication_name] = missed_by_med.get(it.medication_name, 0) + 1
    pct = round(100 * got / expected) if expected else 0
    msg = _l(language, f"Last 6 days: {got} of {expected} doses ticked ({pct}%).", f"கடந்த 6 நாட்கள்: {expected}-இல் {got} மருந்தளவுகள் ({pct}%).", f"पिछले 6 दिन: {expected} में से {got} खुराक ({pct}%)।")
    if pct >= 90:
        msg += " " + _l(language, "That's very consistent — keep it up!", "மிகவும் சீராக உள்ளது — தொடருங்கள்!", "बहुत नियमित — ऐसे ही जारी रखें!")
    elif missed_by_med:
        worst = max(missed_by_med, key=missed_by_med.get)
        msg += " " + _l(language,
                        f"Most missed: {worst} ({missed_by_med[worst]}). A phone alarm at dose times can help. Your doctor sees this report.",
                        f"அதிகம் தவறியது: {worst} ({missed_by_med[worst]}). மருந்து நேரத்தில் அலாரம் வைத்தால் உதவும். இந்த அறிக்கையை உங்கள் மருத்துவர் பார்ப்பார்.",
                        f"सबसे ज़्यादा छूटी: {worst} ({missed_by_med[worst]})। खुराक के समय फ़ोन अलार्म मदद करेगा। यह रिपोर्ट आपके डॉक्टर देखते हैं।")
    return msg


def _vitals(db: Session, patient: Patient, language: str) -> str:
    v = (
        db.query(VitalMeasurement)
        .filter(VitalMeasurement.patient_id == patient.id)
        .order_by(desc(VitalMeasurement.measured_at))
        .first()
    )
    if not v:
        return _l(language,
                  "No readings are recorded yet. You can log BP and sugar on the Health Timeline page.",
                  "இன்னும் அளவீடுகள் பதிவு செய்யப்படவில்லை. 'சுகாதார காலவரிசை' பக்கத்தில் இரத்த அழுத்தம், சர்க்கரை பதிவு செய்யலாம்.",
                  "अभी कोई रीडिंग दर्ज नहीं है। हेल्थ टाइमलाइन पेज पर बीपी और शुगर दर्ज कर सकते हैं।")
    bits = []
    if v.systolic_bp and v.diastolic_bp:
        bits.append(f"BP {v.systolic_bp}/{v.diastolic_bp} mmHg")
    if v.blood_glucose_mg_dl:
        bits.append(_l(language, f"sugar {v.blood_glucose_mg_dl:g} mg/dL", f"சர்க்கரை {v.blood_glucose_mg_dl:g} mg/dL", f"शुगर {v.blood_glucose_mg_dl:g} mg/dL"))
    if v.heart_rate_bpm:
        bits.append(_l(language, f"pulse {v.heart_rate_bpm}/min", f"நாடித்துடிப்பு {v.heart_rate_bpm}/நிமி", f"नब्ज़ {v.heart_rate_bpm}/मिनट"))
    if v.weight_kg:
        bits.append(f"{v.weight_kg:g} kg")
    when = v.measured_at.strftime("%d %b %Y")
    return _l(language, f"Latest reading ({when}): ", f"சமீபத்திய அளவீடு ({when}): ", f"नवीनतम रीडिंग ({when}): ") + ", ".join(bits or ["—"]) + "\n" + _l(
        language,
        "Your doctor interprets these numbers for you; ask at your next visit if something worries you.",
        "இந்த எண்களை உங்கள் மருத்துவர் விளக்குவார்; கவலை இருந்தால் அடுத்த சந்திப்பில் கேளுங்கள்.",
        "इन आँकड़ों का मतलब डॉक्टर बताएँगे; चिंता हो तो अगली विज़िट पर पूछें।",
    )


def _symptoms(db: Session, patient: Patient, language: str) -> str:
    logs = db.query(SymptomLog).filter(SymptomLog.patient_id == patient.id).order_by(desc(SymptomLog.created_at)).limit(5).all()
    if not logs:
        return _l(language, "You haven't logged any symptoms. Use the Symptom Tracker if you feel unwell.",
                  "நீங்கள் அறிகுறி எதுவும் பதிவு செய்யவில்லை. உடல்நலம் சரியில்லையெனில் 'அறிகுறி கண்காணிப்பு' பயன்படுத்தவும்.",
                  "आपने कोई लक्षण दर्ज नहीं किया है। तबीयत ठीक न हो तो 'लक्षण ट्रैकर' इस्तेमाल करें।")
    head = _l(language, "Your recent symptom logs:", "உங்கள் சமீபத்திய அறிகுறி பதிவுகள்:", "आपके हाल के लक्षण:")
    rows = []
    for s in logs:
        reply = f" — {s.doctor_response}" if s.doctor_response else ""
        rows.append(f"• {s.created_at.strftime('%d %b')}: {s.symptom} ({s.severity}/10){reply}")
    return head + "\n" + "\n".join(rows)


def _diagnoses(db: Session, patient: Patient, language: str) -> str:
    dx = db.query(Diagnosis).filter(Diagnosis.patient_id == patient.id).order_by(desc(Diagnosis.diagnosed_date)).limit(6).all()
    rx = db.query(Prescription).filter(Prescription.patient_id == patient.id, Prescription.status == "active").all()
    refs = [r.diagnosis_reference for r in rx if r.diagnosis_reference]
    if not dx and not refs:
        return _l(language, "Your doctor hasn't recorded a diagnosis yet.", "உங்கள் மருத்துவர் இன்னும் நோயறிதலைப் பதிவு செய்யவில்லை.", "डॉक्टर ने अभी कोई निदान दर्ज नहीं किया है।")
    lines = [f"• {d.condition_name} ({d.diagnosed_date.isoformat()})" for d in dx]
    lines += [f"• {r}" for r in refs if all(r != d.condition_name for d in dx)]
    return _l(language, "What your doctor recorded:", "உங்கள் மருத்துவர் பதிவு செய்தது:", "डॉक्टर ने यह दर्ज किया है:") + "\n" + "\n".join(lines) + "\n" + _l(
        language,
        "For what this means for you, please ask your doctor.",
        "இது உங்களுக்கு என்ன பொருள் என்பதை உங்கள் மருத்துவரிடம் கேளுங்கள்.",
        "इसका आपके लिए क्या मतलब है, यह डॉक्टर से पूछें।",
    )


# ---------------------------------------------------------------------
# Follow-up suggestions
# ---------------------------------------------------------------------


def suggestions_for(db: Session, patient: Patient | None, language: str, intent: str, med_names: list[str] | None = None) -> list[str]:
    s: list[str] = []
    if patient is None:
        return [_l(language, "How do I prevent dengue?", "டெங்குவை எப்படித் தடுப்பது?", "डेंगू से कैसे बचें?")]
    has_doctor = bool(_care_team(db, patient))
    if not has_doctor:
        s.append(_l(language, "How do I choose a doctor?", "மருத்துவரை எப்படித் தேர்வு செய்வது?", "डॉक्टर कैसे चुनूँ?"))
    if med_names:
        name = med_names[0]
        s.append(_l(language, f"Side effects of {name}?", f"{name} பக்க விளைவுகள்?", f"{name} के साइड इफेक्ट?"))
    if intent != "doses_today":
        s.append(_l(language, "What should I take now?", "இப்போது என்ன மருந்து எடுக்க வேண்டும்?", "अभी कौन सी दवा लेनी है?"))
    if intent != "adherence":
        s.append(_l(language, "How consistent have I been?", "நான் எவ்வளவு சீராக மருந்து எடுத்தேன்?", "मैं दवा कितनी नियमित ले रहा हूँ?"))
    if intent != "next_appointment":
        s.append(_l(language, "When is my next appointment?", "என் அடுத்த நியமனம் எப்போது?", "मेरा अगला अपॉइंटमेंट कब है?"))
    if intent != "my_doctor" and has_doctor:
        s.append(_l(language, "Who is my doctor?", "என் மருத்துவர் யார்?", "मेरे डॉक्टर कौन हैं?"))
    return s[:4]


# ---------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------


def _last_medicine_from_history(history: list[dict], items: list) -> Any | None:
    for turn in reversed(history[-6:]):
        found = _find_medicine(turn.get("text", ""), items)
        if found:
            return found
    return None


def conversational_reply(
    db: Session,
    *,
    question: str,
    language: str,
    patient: Patient | None,
    history: list[dict],
    tz_offset_minutes: int = 0,
) -> dict[str, Any] | None:
    """Returns a full assistant response for conversational/record intents, or None to fall through to retrieval."""
    q = question.strip()
    ql = q.lower()
    local_now = datetime.now(timezone.utc) - timedelta(minutes=tz_offset_minutes)
    first_name = None
    if patient is not None:
        u = db.get(User, patient.user_id)
        first_name = (u.full_name.split()[0] if u and u.full_name else None)

    def resp(reply: str, intent: str, route: str | None = None, label: str | None = None, meds: list[str] | None = None) -> dict:
        actions = [{"label": label or _l(language, "Open", "திற", "खोलें"), "route": route}] if route else []
        return {
            "reply": reply,
            "intent": intent,
            "provider": "conversation",
            "emergency_escalated": False,
            "prompt_injection_blocked": False,
            "sources": [{"title": "Your MediBridge health record", "citation": "Doctor-signed EHR entries"}] if intent not in ("greeting", "thanks", "help", "bye") else [],
            "suggested_actions": actions,
            "follow_up_suggestions": suggestions_for(db, patient, language, intent, meds),
        }

    words = len(re.findall(r"\w+", ql))

    # Small talk
    if re.search(P_GREETING, ql) and words <= 6:
        hello = _pick(language, [
            (f"Hello{', ' + first_name if first_name else ''}! How can I help you today?",
             f"வணக்கம்{' ' + first_name if first_name else ''}! இன்று நான் எப்படி உதவலாம்?",
             f"नमस्ते{' ' + first_name if first_name else ''}! आज मैं कैसे मदद करूँ?"),
            (f"Hi{' ' + first_name if first_name else ''} 👋 What would you like to know?",
             f"வணக்கம்{' ' + first_name if first_name else ''} 👋 என்ன தெரிந்துகொள்ள விரும்புகிறீர்கள்?",
             f"नमस्ते{' ' + first_name if first_name else ''} 👋 आप क्या जानना चाहेंगे?"),
        ])
        extra = ""
        if patient is not None:
            pairs = _active_items(db, patient, local_now)
            if pairs:
                from app.api.features import derive_slots
                total = sum(len(derive_slots(it.frequency, it.timing_slots)) for _, it in pairs)
                taken = db.query(MedicationDoseLog).filter(
                    MedicationDoseLog.patient_id == patient.id,
                    MedicationDoseLog.dose_date == local_now.date(),
                    MedicationDoseLog.status == "taken",
                ).count()
                extra = "\n" + _l(language, f"You've ticked {taken} of {total} doses today.", f"இன்று {total}-இல் {taken} மருந்தளவுகளைக் குறித்துள்ளீர்கள்.", f"आज आपने {total} में से {taken} खुराकों पर टिक लगाया है।")
            elif not _care_team(db, patient):
                extra = "\n" + _l(language, "Tip: start by choosing your doctor from 'Find a Doctor'.", "குறிப்பு: 'மருத்துவரைத் தேடு' மூலம் உங்கள் மருத்துவரைத் தேர்வு செய்து தொடங்குங்கள்.", "सुझाव: 'डॉक्टर खोजें' से अपना डॉक्टर चुनकर शुरू करें।")
        return resp(hello + extra, "greeting")

    if re.search(P_BYE, ql) and words <= 6:
        return resp(_pick(language, [
            ("Take care! I'm here whenever you need me.", "கவனமாக இருங்கள்! தேவைப்படும்போது நான் இங்கே இருக்கிறேன்.", "ध्यान रखें! ज़रूरत हो तो मैं यहीं हूँ।"),
            ("Goodbye — and don't forget to tick your doses.", "போய் வாருங்கள் — மருந்தளவுகளைக் குறிக்க மறக்காதீர்கள்.", "अलविदा — खुराकों पर टिक लगाना न भूलें।"),
        ]), "bye")

    if re.search(P_THANKS, ql) and words <= 3:
        return resp(_pick(language, [
            ("You're welcome! Anything else?", "மகிழ்ச்சி! வேறு ஏதாவது?", "आपका स्वागत है! और कुछ?"),
            ("Happy to help. Ask me anything about your medicines or appointments.", "உதவியதில் மகிழ்ச்சி. மருந்துகள் அல்லது நியமனங்கள் பற்றி எதையும் கேளுங்கள்.", "मदद करके खुशी हुई। दवाओं या अपॉइंटमेंट के बारे में कुछ भी पूछें।"),
        ]), "thanks")

    if re.search(P_HELP, ql):
        return resp(_l(language,
                       "I can help with:\n• what to take now and what's left today\n• any of your medicines — what it's for, with food or milk, side effects, a missed dose\n• how consistent you've been with your doses\n• your doctor, request status and next appointment\n• your latest readings, symptoms and what your doctor recorded\n• health questions — symptoms like fever or headache, conditions like diabetes, BP or thyroid, and lab tests like HbA1c or haemoglobin\nI don't diagnose or change doses — your doctor does that.",
                       "நான் உதவக்கூடியவை:\n• இப்போது என்ன எடுக்க வேண்டும், இன்று மீதமுள்ளவை\n• உங்கள் மருந்துகள் — எதற்காக, எப்போது, பக்க விளைவுகள்\n• மருந்தை எவ்வளவு சீராக எடுத்தீர்கள்\n• உங்கள் மருத்துவர், கோரிக்கை நிலை, அடுத்த நியமனம்\n• சமீபத்திய அளவீடுகள், அறிகுறிகள்\n• பொதுவான நோய்களைத் தடுப்பது\nநான் நோயறிதல் செய்யவோ அளவை மாற்றவோ மாட்டேன் — அது மருத்துவரின் பணி.",
                       "मैं इनमें मदद कर सकता हूँ:\n• अभी क्या लेना है और आज क्या बाकी है\n• आपकी कोई भी दवा — किस लिए, कब लेनी है, साइड इफेक्ट\n• आप खुराकें कितनी नियमित ले रहे हैं\n• आपके डॉक्टर, अनुरोध की स्थिति और अगला अपॉइंटमेंट\n• नवीनतम रीडिंग, लक्षण और डॉक्टर ने क्या दर्ज किया\n• आम बीमारियों से बचाव\nमैं निदान नहीं करता और खुराक नहीं बदलता — यह डॉक्टर का काम है।"),
                    "help")

    if patient is None:
        return None

    items = [it for _, it in _active_items(db, patient, local_now)]

    # A medicine named in the question, or "its side effects?" right after talking about one
    med = _find_medicine(ql, items)
    if med is None and re.search(P_MED_FOLLOWUP, ql) and words <= 12 and not kb.find_topics(q, kinds=("symptom", "condition", "lab", "lifestyle")):
        # "its side effects?" right after talking about one of the patient's medicines
        med = _last_medicine_from_history(history[-2:], items)
    if med is not None:
        focused = _medicine_focus(db, patient, med, q, language, local_now)
        return resp(focused or _medicine_detail(db, patient, med, language, local_now), "medicine_detail", "/patient/medicines",
                    _l(language, "Open My Medicines", "என் மருந்துகள் திற", "मेरी दवाइयाँ खोलें"), [med.medication_name])

    if re.search(P_DOSES_TODAY, ql) and re.search(r"medicine|medication|dose|tablet|pill|take|மருந்து|दवा|खुराक|गोली", ql):
        text, names = _doses_today(db, patient, language, local_now)
        return resp(text, "doses_today", "/patient/medicines", _l(language, "Tick doses", "மருந்தளவுகளைக் குறி", "खुराक पर टिक करें"), names[:1])

    if re.search(P_ADHERENCE, ql):
        return resp(_adherence(db, patient, language, local_now), "adherence", "/patient/medicines")

    if re.search(P_MY_DOCTOR, ql):
        route = "/patient/find-doctor" if not _care_team(db, patient) else "/patient/appointments"
        return resp(_my_doctor(db, patient, language), "my_doctor", route)

    if re.search(r"\b(choose|find|select|pick|change)\b.*\bdoctor\b|மருத்துவரை.*தேர்வு|डॉक्टर (कैसे )?चुन", ql):
        return resp(_l(language,
                       "Open 'Find a Doctor', describe what you need (for example 'fever and body pain for 3 days'), and the best-matching doctors are shown first. Pick one and send the request — the doctor accepts and books your first visit, which is in person.",
                       "'மருத்துவரைத் தேடு' திறந்து உங்கள் தேவையை எழுதுங்கள் (எ.கா. '3 நாட்களாக காய்ச்சல், உடல் வலி'). பொருத்தமான மருத்துவர்கள் முதலில் காட்டப்படுவார்கள். ஒருவரைத் தேர்ந்தெடுத்து கோரிக்கை அனுப்புங்கள் — மருத்துவர் ஏற்று முதல் நேரடி சந்திப்பை பதிவு செய்வார்.",
                       "'डॉक्टर खोजें' खोलें, अपनी ज़रूरत लिखें (जैसे '3 दिन से बुखार और बदन दर्द')। सबसे उपयुक्त डॉक्टर पहले दिखेंगे। एक चुनकर अनुरोध भेजें — डॉक्टर स्वीकार करके आपकी पहली विज़िट (क्लिनिक में) बुक करेंगे।"),
                    "choose_doctor", "/patient/find-doctor", _l(language, "Find a Doctor", "மருத்துவரைத் தேடு", "डॉक्टर खोजें"))

    if re.search(P_REPORTS, ql) and not _asks_kb_advice(ql):
        return resp(_my_reports(db, patient, language), "my_reports", "/patient/documents",
                    _l(language, "Open my reports", "என் அறிக்கைகள்", "मेरी रिपोर्ट खोलें"))

    if re.search(P_VITALS, ql):
        return resp(_vitals(db, patient, language), "vitals", "/patient/timeline")

    if re.search(P_SYMPTOMS, ql):
        return resp(_symptoms(db, patient, language), "symptoms", "/patient/symptoms")

    if re.search(P_DIAGNOSIS, ql):
        return resp(_diagnoses(db, patient, language), "diagnosis", "/patient/prescriptions")

    return None


# ---------------------------------------------------------------------
# General health questions (built-in knowledge)
# ---------------------------------------------------------------------

_PRONOUN_FOLLOWUP = re.compile(r"\b(it|its|this|that|these|those|them|they)\b|\bwhat about\b|\band\b\s*\w+\s*\?$|அது|இது|यह|वह|इसका|उसका")


def _topic_from_history(history: list[dict]) -> dict | None:
    for turn in reversed(history[-6:]):
        if turn.get("role") != "user":
            continue
        found = kb.find_topics(turn.get("text", ""))
        if found:
            return found[0]
    return None



_ADVICE_ASPECTS = {"diet", "treatment", "self_care", "causes", "prevention", "food", "side_effects", "symptoms", "red_flags"}


def _asks_kb_advice(ql: str) -> bool:
    """'My platelets are low, what should I eat?' is a health question about a named topic, not a request to list reports."""
    return bool(kb.find_topics(ql)) and bool(_ADVICE_ASPECTS & set(kb.detect_aspects(ql)))


# Knowledge-base lab topics -> keys of the values read from uploaded reports
_LAB_KEYS = {
    "lab_hb": ["haemoglobin"], "lab_hba1c": ["hba1c"], "lab_glucose": ["fasting glucose", "random glucose", "post-meal glucose"],
    "lab_tsh": ["tsh"], "lab_lipids": ["ldl cholesterol", "total cholesterol", "triglycerides", "hdl cholesterol"],
    "lab_creatinine": ["creatinine"], "lab_platelets": ["platelets"], "lab_wbc": ["wbc"],
    "lab_cbc": ["haemoglobin", "platelets", "wbc"], "lab_lft": ["total bilirubin", "alt (sgpt)", "ast (sgot)"], "lab_esr_crp": ["esr", "crp"],
}
_BLEEDING_RISK_MEDS = {"med_ibuprofen"}


def _latest_findings(db: Session, patient: Patient | None) -> list[dict]:
    """Values read from the patient's uploaded reports, newest report first (each with its report's title and date)."""
    if patient is None:
        return []
    from app.ai.reports import patient_report_brief

    out = []
    for r in patient_report_brief(db, patient):
        for f in r["findings"]:
            out.append({**f, "report": r["title"], "date": r["date"]})
    return out


def _finding_text(f: dict, language: str) -> str:
    if f["status"] == "positive":
        return _l(language, f"{f['test']}: positive", f"{f['test']}: பாசிட்டிவ்", f"{f['test']}: पॉज़िटिव")
    word = {"high": ("high", "அதிகம்", "ज़्यादा"), "low": ("low", "குறைவு", "कम"), "normal": ("normal", "சாதாரணம்", "सामान्य")}[f["status"]]
    return f"{f['test']}: {f['value']:g} {f['unit']} — " + _l(language, *word) + f" (ref {f['reference']})"


def _personal_note(topic: dict, language: str, findings: list[dict]) -> str | None:
    """Connect a general answer to the patient's own uploaded reports, when they bear on it."""
    if not findings:
        return None
    tid = topic["id"]
    relevant: list[dict] = []
    if topic["kind"] == "lab":
        keys = _LAB_KEYS.get(tid, [])
        seen: set[str] = set()
        for f in findings:  # newest first: keep the latest value of each test
            if f["key"] in keys and f["key"] not in seen:
                seen.add(f["key"])
                relevant.append(f)
    elif topic["kind"] in ("condition", "symptom"):
        relevant = [f for f in findings if f["status"] != "normal" and (kb.LAB_CONDITION.get((f["key"], f["status"])) == tid or f.get("topic") == tid)]
    elif tid in _BLEEDING_RISK_MEDS:
        risky = [
            f for f in findings
            if (f.get("topic") == "dengue" and f["status"] == "positive")
            or (f["key"] == "platelets" and f["status"] == "low")
            or (f["key"] == "creatinine" and f["status"] == "high")
        ]
        if not risky:
            return None
        name = topic["name"].split(" (")[0]
        lines = "\n".join(f"• {_finding_text(f, language)}" for f in risky[:3])
        return _l(
            language,
            f"⚠ Please don't take {name} without asking your doctor first. Your recent report shows:\n{lines}\n"
            "With these results this kind of painkiller can raise the risk of bleeding or kidney trouble. Paracetamol is usually the safer choice for fever — as your doctor advises.",
            f"⚠ மருத்துவரிடம் கேட்காமல் {name} எடுக்க வேண்டாம். உங்கள் சமீபத்திய அறிக்கை:\n{lines}\nகாய்ச்சலுக்கு பொதுவாக பாராசிட்டமால் பாதுகாப்பானது — மருத்துவர் கூறியபடி.",
            f"⚠ डॉक्टर से पूछे बिना {name} न लें। आपकी हाल की रिपोर्ट:\n{lines}\nबुखार के लिए आमतौर पर पैरासिटामोल सुरक्षित है — डॉक्टर की सलाह से।",
        )
    if not relevant:
        return None
    src = relevant[0]
    lines = "\n".join(f"• {_finding_text(f, language)}" for f in relevant[:4])
    head = _l(language, f"From your report \"{src['report']}\" ({src['date']}):", f"உங்கள் அறிக்கை \"{src['report']}\" ({src['date']}):",
              f"आपकी रिपोर्ट \"{src['report']}\" ({src['date']}):")
    return f"{head}\n{lines}"


def _lab_to_condition(topic: dict, question: str, findings: list[dict]) -> dict | None:
    """Diet/treatment questions about a lab value ('my platelets are low, what should I eat?') are answered for the condition behind it."""
    asked = set(kb.detect_aspects(question))
    if topic["kind"] != "lab" or not (_ADVICE_ASPECTS & asked):
        return None
    for key in _LAB_KEYS.get(topic["id"], []):
        status = "low" if "low" in asked else "high" if "high" in asked else next(
            (f["status"] for f in findings if f["key"] == key and f["status"] in ("low", "high")), None)
        cond = kb.LAB_CONDITION.get((key, status)) if status else None
        if cond and cond in kb.TOPICS:
            return kb.TOPICS[cond]
    return None


def knowledge_reply(db: Session, question: str, language: str, patient: Patient | None, history: list[dict]) -> dict[str, Any] | None:
    """Answer a general health question from the built-in knowledge, following up on the last topic if needed."""
    q = question.strip()
    topics = kb.find_topics(q)
    via_history = False
    if not topics:
        aspects = kb.detect_aspects(q)
        words = len(re.findall(r"\w+", q))
        if (aspects or _PRONOUN_FOLLOWUP.search(q.lower())) and words <= 14:
            prev = _topic_from_history(history)
            if prev:
                topics, via_history = [prev], True
    if not topics:
        return None

    topic = topics[0]
    findings = _latest_findings(db, patient)
    note = _personal_note(topic, language, findings)
    cond = _lab_to_condition(topic, q, findings)
    if cond:
        topic = cond  # the lab's personal note stays: it says why the condition is being discussed
    complaint = kb.is_complaint(q) and not via_history
    reply, shown = kb.answer(topic, q, language, complaint=complaint)
    if note:
        reply = f"{note}\n\n{reply}"

    actions: list[dict[str, str]] = []
    if patient is not None and topic["kind"] in ("symptom", "condition") and complaint:
        actions.append({"label": _l(language, "Log this symptom", "அறிகுறியைப் பதிவு செய்", "लक्षण दर्ज करें"), "route": "/patient/symptoms"})
        reply += "\n\n" + _l(
            language,
            "If it doesn't settle, log it in the Symptom Tracker — your doctor is alerted when it needs attention.",
            "சரியாகவில்லை என்றால், 'அறிகுறி கண்காணிப்பு' பக்கத்தில் பதிவு செய்யுங்கள் — தேவைப்பட்டால் மருத்துவருக்குத் தெரிவிக்கப்படும்.",
            "ठीक न हो तो 'लक्षण ट्रैकर' में दर्ज करें — ज़रूरत पड़ने पर डॉक्टर को सूचना जाएगी।",
        )
    elif patient is not None and topic["kind"] == "lab":
        actions.append({"label": _l(language, "My reports", "என் அறிக்கைகள்", "मेरी रिपोर्ट"), "route": "/patient/documents"})

    suggestions = kb.topic_suggestions(topic, shown) if language == "en" else []
    if len(suggestions) < 2:
        suggestions += [x for x in suggestions_for(db, patient, language, "health_info") if x not in suggestions]
    related = [t for t in topics[1:] if t["id"] != topic["id"]]
    if related and language == "en":
        suggestions.append(f"Tell me about {related[0]['name'].split(' (')[0].lower()}")
    return {
        "reply": reply,
        "intent": "health_info",
        "topic": topic["id"],
        "provider": "knowledge_base",
        "emergency_escalated": False,
        "prompt_injection_blocked": False,
        "sources": [{"title": f"{topic['name']} — patient education", "citation": "WHO / NHS / MedlinePlus / ICMR patient information"}],
        "suggested_actions": actions,
        "follow_up_suggestions": suggestions[:4],
    }


def patient_context_text(db: Session, patient: Patient | None, local_now: datetime) -> str | None:
    """A short plain-text summary of the patient's own record, for the language model."""
    if patient is None:
        return None
    from app.api.features import derive_slots
    from app.models.clinical import Allergy

    u = db.get(User, patient.user_id)
    lines = []
    age = None
    if patient.date_of_birth:
        d = patient.date_of_birth
        t = local_now.date()
        age = t.year - d.year - ((t.month, t.day) < (d.month, d.day))
    lines.append(f"Patient: {u.full_name if u else 'Patient'}" + (f", {age} years" if age is not None else "") + (f", {patient.biological_sex}" if getattr(patient, 'biological_sex', None) else ""))
    team = _care_team(db, patient)
    lines.append("Doctor: " + (", ".join(team) if team else "none chosen yet"))
    pairs = _active_items(db, patient, local_now)
    if pairs:
        meds = []
        for _, it in pairs:
            slots = ", ".join(derive_slots(it.frequency, it.timing_slots))
            meds.append(f"{it.medication_name} {it.dosage} ({slots}; {it.food_timing or 'no food instruction'}; for {it.purpose or 'not stated'})")
        lines.append("Current medicines: " + "; ".join(meds))
    allergies = db.query(Allergy).filter(Allergy.patient_id == patient.id).all()
    if allergies:
        lines.append("Allergies: " + ", ".join(a.allergen for a in allergies))
    diags = db.query(Diagnosis).filter(Diagnosis.patient_id == patient.id, Diagnosis.clinical_status == "active").limit(5).all()
    if diags:
        lines.append("Active diagnoses: " + ", ".join(d.condition_name for d in diags))
    since = datetime.now(timezone.utc) - timedelta(days=14)
    symptoms = db.query(SymptomLog).filter(SymptomLog.patient_id == patient.id, SymptomLog.created_at >= since).limit(5).all()
    if symptoms:
        lines.append("Symptoms logged in the last 2 weeks: " + ", ".join(f"{s.symptom} ({s.severity}/10)" for s in symptoms))
    v = db.query(VitalMeasurement).filter(VitalMeasurement.patient_id == patient.id).order_by(desc(VitalMeasurement.measured_at)).first()
    if v and v.systolic_bp:
        lines.append(f"Latest BP: {v.systolic_bp}/{v.diastolic_bp} mmHg")
    nxt = (
        db.query(Appointment)
        .filter(Appointment.patient_id == patient.id, Appointment.status == "scheduled", Appointment.scheduled_start >= datetime.now(timezone.utc))
        .order_by(Appointment.scheduled_start)
        .first()
    )
    if nxt:
        lines.append(f"Next appointment: {nxt.scheduled_start.isoformat()} UTC ({nxt.appointment_type})")
    abnormal = [f for f in _latest_findings(db, patient) if f["status"] != "normal"][:6]
    if abnormal:
        lines.append("Abnormal values in uploaded reports: " + "; ".join(_finding_text(f, "en") for f in abnormal))
    return "\n".join(lines)
