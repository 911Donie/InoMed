"""Life rehearsal and strip check endpoints. The rules live in app.care; an AI engine only helps where noted."""
from collections import defaultdict
from datetime import timedelta
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.ai import service, tasks
from app.ai.providers import Photo
from app.api.care_loop import _alert_care_team, _audit, _medicines, _now, _today
from app.api.features import SLOTS, _aware, _notify, _own_patient, derive_slots
from app.care import explain, rehearsal, strip, teachback
from app.care.remedies import REMEDIES, display_drug
from app.care.rehearsal import Routine
from app.database.session import get_db
from app.models.care_loop import PatientRoutine, RemedyLog, TeachBackSession
from app.models.clinical import Allergy, Appointment
from app.models.enums import AppointmentStatus, UserRole
from app.models.features import MedicationDoseLog
from app.models.organization import Doctor, Patient
from app.models.user import User
from app.schemas.ai_engine import DayDescription, PractiseRequest, RehearsalRequest, StripCheck
from app.security.permissions import (
    assert_patient_access,
    authorised_patient_ids_for_doctor,
    get_current_user,
    require_roles,
    require_verified_doctor,
)

router = APIRouter(tags=["Life rehearsal"])
patient_only = require_roles(UserRole.PATIENT)

MAX_PHOTO_BYTES = 4 * 1024 * 1024
_PHOTO_TYPES = {b"\xff\xd8\xff": "image/jpeg", b"\x89PNG\r\n\x1a\n": "image/png"}


# ---------------------------------------------------------------- shared reads


def _routine(db: Session, patient: Patient) -> Routine | None:
    row = db.get(PatientRoutine, patient.id)
    return Routine(**row.day) if row else None


def _routine_view(db: Session, patient: Patient) -> dict | None:
    row = db.get(PatientRoutine, patient.id)
    return {"day": row.day, "recorded_by": row.recorded_by, "updated_at": _aware(row.updated_at).isoformat()} if row else None


def _line(item, duration_days: int | None = None) -> dict:
    return {
        "medication_name": item.medication_name, "frequency": item.frequency, "slots": derive_slots(item.frequency, item.timing_slots),
        "food_timing": item.food_timing, "duration_days": duration_days or item.duration_days,
    }


def _days_left(m: dict) -> int:
    return max(1, (m["rx"].created_at.date() + timedelta(days=m["item"].duration_days) - _today()).days)


def _current_fit(r: Routine, meds: list[dict]) -> dict:
    """The medicines already running, played over the days they still have to go."""
    return rehearsal.rehearse(r, [_line(m["item"], _days_left(m)) for m in meds], [], _today())


def _save_routine(db: Session, patient: Patient, day: Routine, by: str) -> None:
    row = db.get(PatientRoutine, patient.id)
    if row is None:
        row = PatientRoutine(patient_id=patient.id, is_demo=patient.is_demo)
        db.add(row)
    row.day, row.recorded_by, row.updated_at = day.model_dump(), by, _now()


def _serious(fit: dict) -> set[tuple[str, str]]:
    return {(m["medicine"], f["code"]) for m in fit["medicines"] for f in m["findings"] if f["serious"]}


# ---------------------------------------------------------------- the patient's day


@router.get("/routine/me")
def my_routine(user: User = Depends(patient_only), db: Session = Depends(get_db)):
    patient = _own_patient(db, user)
    r = _routine(db, patient)
    return {"routine": _routine_view(db, patient), "fit": _current_fit(r, _medicines(db, patient)) if r else None}


@router.put("/routine/me")
def save_my_routine(payload: Routine, request: Request, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    patient = _own_patient(db, user)
    meds, before = _medicines(db, patient), _routine(db, patient)
    known = _serious(_current_fit(before, meds)) if before else set()
    _save_routine(db, patient, payload, "patient")
    fit, told = _current_fit(payload, meds), 0
    if _serious(fit) - known:
        told = _alert_care_team(db, patient.id, "A medicine may clash with a patient's day", "A patient described their day and a medicine needs your review. Sign in to see it.", "/doctor")
    _audit(db, request, user, patient.id, "patient_routine", patient.id, "save_routine", doctors_notified=told)
    db.commit()
    return {"routine": _routine_view(db, patient), "fit": fit, "doctors_notified": told}


@router.post("/routine/me/describe")
def describe_my_day(payload: DayDescription, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    """Turns a spoken or typed description into times the patient can check. Nothing is saved here."""
    patient = _own_patient(db, user)
    got = service.ask(db, feature="listening", user=user, patient=patient, system=tasks.LISTEN_DAY, text=f"<patient_words>{payload.text}</patient_words>", answer_type=tasks.HeardDay)
    db.commit()
    if got.value is None:
        return {"day": None, "why": got.why}
    return {"day": _usable_day(got.value), "skips_meals": got.value.skips_meals, "engine": got.engine, "why": None}


def _usable_day(heard: tasks.HeardDay) -> dict:
    """Keeps only the fields that pass the same checks as the form, one by one."""
    base = {"wake": "06:00", "sleep": "22:00"}
    out: dict = {}
    raw = heard.model_dump(exclude={"skips_meals"})
    if not (raw["away_from"] and raw["away_to"]):
        raw["away_from"] = raw["away_to"] = None
    for group in (("wake",), ("sleep",), ("breakfast",), ("lunch",), ("dinner",), ("away_from", "away_to"), ("away_days",), ("can_take_away",), ("tea",), ("fasts_ramadan",), ("fast_days",)):
        part = {k: raw[k] for k in group if raw[k] not in (None, [], False) or k == "can_take_away" and raw[k] is False}
        if not part:
            continue
        try:
            Routine(**{**base, **part})
        except ValidationError:
            continue
        out.update(part)
    return out


@router.put("/patients/{patient_id}/routine")
def save_patient_routine(
    patient_id: uuid.UUID, payload: Routine, request: Request,
    doctor: Doctor = Depends(require_verified_doctor), user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """For patients without a phone: the doctor fills in the day together with them."""
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=True)
    _save_routine(db, patient, payload, "doctor")
    _audit(db, request, user, patient.id, "patient_routine", patient.id, "save_routine")
    db.commit()
    return {"routine": _routine_view(db, patient)}


@router.post("/patients/{patient_id}/routine-request")
def request_routine(
    patient_id: uuid.UUID, request: Request,
    doctor: Doctor = Depends(require_verified_doctor), user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=True)
    _notify(db, patient.user_id, "care_loop", "Your doctor asks about your day", "Please take one minute to describe an ordinary day.", "/patient/my-day")
    _audit(db, request, user, patient.id, "patient_routine", patient.id, "request_routine")
    db.commit()
    return {"status": "requested"}


# ---------------------------------------------------------------- the rehearsal


def _notes(db: Session, patient: Patient, drafts: list[dict]) -> list[dict]:
    """What this patient's own record says about plans like this one."""
    notes: list[dict] = []
    slots = {s for d in drafts for s in d["slots"] if not teachback.is_as_needed(d["frequency"])}
    since, taken, expected = _today() - timedelta(days=14), defaultdict(int), defaultdict(int)
    for m in _medicines(db, patient):
        first = max(since, m["rx"].created_at.date())
        if teachback.is_as_needed(m["item"].frequency):
            continue
        for slot in derive_slots(m["item"].frequency, m["item"].timing_slots):
            expected[slot] += max(0, (_today() - first).days)
    for (slot,) in db.query(MedicationDoseLog.slot).filter(
        MedicationDoseLog.patient_id == patient.id, MedicationDoseLog.status == "taken", MedicationDoseLog.dose_date >= since, MedicationDoseLog.dose_date < _today(),
    ):
        taken[slot] += 1
    for slot in SLOTS:
        if slot in slots and expected[slot] >= 5 and taken[slot] / expected[slot] < 0.6:
            notes.append({"code": "slot_often_missed", "params": {"slot": slot, "taken": taken[slot], "expected": expected[slot]}})

    wrong: dict[str, int] = defaultdict(int)
    for (results,) in db.query(TeachBackSession.results).filter(TeachBackSession.patient_id == patient.id, TeachBackSession.status == "completed"):
        for topic, r in (results or {}).items():
            wrong[topic] += r["status"] != "understood"
    for topic in ("missed_dose", "stopping", "food", "timing"):
        if wrong[topic]:
            notes.append({"code": "misunderstood_before", "params": {"topic": topic}})

    visit = (
        db.query(Appointment.scheduled_start)
        .filter(Appointment.patient_id == patient.id, Appointment.scheduled_start > _now(), Appointment.status.in_([AppointmentStatus.SCHEDULED.value, AppointmentStatus.RESCHEDULED.value]))
        .order_by(Appointment.scheduled_start)
        .first()
    )
    if visit:
        for d in drafts:
            ends = _today() + timedelta(days=d["duration_days"])
            gap = (visit[0].date() - ends).days
            if gap > 0 and not teachback.is_as_needed(d["frequency"]):
                notes.append({"code": "runs_out_early", "params": {"medicine": display_drug(d["medication_name"]), "days": gap, "ends": ends.isoformat(), "visit": visit[0].date().isoformat()}})
    return notes


@router.post("/patients/{patient_id}/rehearsal")
def rehearse_prescription(
    patient_id: uuid.UUID, payload: RehearsalRequest, request: Request,
    doctor: Doctor = Depends(require_verified_doctor), user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """Runs while the doctor types. No AI here: the same draft always gives the same answer."""
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    r = _routine(db, patient)
    drafts = [_line(i) for i in payload.items]
    active = [_line(m["item"]) for m in _medicines(db, patient)]
    return {
        "routine": _routine_view(db, patient),
        "run": rehearsal.rehearse(r, drafts, active, _today()) if r else None,
        "notes": _notes(db, patient, drafts),
        "language": patient.user.preferred_language,
        "ai_allowed": service.patient_allows(db, patient),
    }


@router.post("/patients/{patient_id}/rehearsal/practise")
def practise_explanation(
    patient_id: uuid.UUID, payload: PractiseRequest, request: Request,
    doctor: Doctor = Depends(require_verified_doctor), user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """The doctor explains; a simulated patient answers. What was covered is decided by rules, with or without AI."""
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    item, drug = payload.item, display_drug(payload.item.medication_name)
    slots = derive_slots(item.frequency, item.timing_slots)
    checked = explain.check(teachback.expected_from(item, slots), payload.said)

    r = _routine(db, patient)
    findings = []
    if r:
        active = [_line(m["item"]) for m in _medicines(db, patient)]
        findings = rehearsal.rehearse(r, [_line(item)], active, _today())["medicines"][0]["findings"]
    lang = patient.user.preferred_language if patient.user.preferred_language in explain.LANGS else "en"
    reply = explain.simulated_reply(checked, drug, findings)
    out = {
        "topics": checked["topics"], "hard_words": checked["hard_words"], "spans": checked["heard"]["spans"], "said": checked["heard"]["text"],
        "language": lang, "reply": reply[lang], "reply_in_english": reply["en"], "advice": None, "engine": None,
    }

    wrong_before = [n["params"]["topic"] for n in _notes(db, patient, []) if n["code"] == "misunderstood_before"]
    remedies = [REMEDIES[k]["label"]["en"] for (k,) in db.query(RemedyLog.remedy_key).filter(RemedyLog.patient_id == patient.id, RemedyLog.status == "active", RemedyLog.remedy_key.is_not(None))]
    got = service.ask(
        db, feature="rehearsal", user=user, patient=patient, answer_type=tasks.SimulatedPatient, text=f"<doctor_words>{payload.said}</doctor_words>",
        system=tasks.simulated_patient_prompt(
            language=lang, age=(_today() - patient.date_of_birth).days // 365 if patient.date_of_birth else None,
            routine=r.model_dump(exclude_none=True) if r else {}, instruction=teachback.instruction_sentence(item, slots)["en"],
            wrong_before=wrong_before, problems=sorted({f["code"] for f in findings}), remedies=remedies,
        ),
    )
    db.commit()
    if got.value is not None:
        out.update(reply=got.value.reply, reply_in_english=got.value.reply_in_english, advice=got.value.advice, engine=got.engine)
    return {**out, "why": got.why}


@router.get("/doctors/me/rehearsal-review")
def rehearsal_review(doctor: Doctor = Depends(require_verified_doctor), db: Session = Depends(get_db)):
    """Was the rehearsal right? Doses it says do not fit, set against what patients really ticked off in 14 days."""
    total = {"fit": {"doses": 0, "missed": 0}, "no_fit": {"doses": 0, "missed": 0}}
    rows, demo = [], False
    ids = authorised_patient_ids_for_doctor(db, doctor)
    for patient, person in db.query(Patient, User).join(User, Patient.user_id == User.id).filter(Patient.id.in_(ids or [])):
        r = _routine(db, patient)
        if not r:
            continue
        meds, since = _medicines(db, patient), _today() - timedelta(days=14)
        logs = db.query(MedicationDoseLog.prescription_item_id, MedicationDoseLog.dose_date, MedicationDoseLog.slot).filter(
            MedicationDoseLog.patient_id == patient.id, MedicationDoseLog.status == "taken", MedicationDoseLog.dose_date >= since,
        ).all()
        mine = {"fit": {"doses": 0, "missed": 0}, "no_fit": {"doses": 0, "missed": 0}}
        for m in meds:
            first = max(since, m["rx"].created_at.date())
            days = [first + timedelta(days=n) for n in range((_today() - first).days)]  # today is not over yet
            taken = {(d, s) for item_id, d, s in logs if item_id == m["item"].id}
            others = [_line(o["item"]) for o in meds if o is not m]
            one = rehearsal.compare_with_reality(r, _line(m["item"]), others, taken, days)
            for side in mine:
                for k in ("doses", "missed"):
                    mine[side][k] += one[side][k]
                    total[side][k] += one[side][k]
        if mine["fit"]["doses"] + mine["no_fit"]["doses"]:
            demo = demo or patient.is_demo
            rows.append({"patient_id": str(patient.id), "name": person.full_name, **mine})
    rows.sort(key=lambda x: -x["no_fit"]["doses"])
    return {"days": 14, "total": total, "patients": rows, "includes_demo_data": demo}


# ---------------------------------------------------------------- check a strip


@router.post("/strip-check/photo")
def read_strip_photo(photo: UploadFile = File(...), user: User = Depends(patient_only), db: Session = Depends(get_db)):
    """Reads the label only. The photo is sent to the chosen AI service once and is never stored here."""
    patient = _own_patient(db, user)
    data = photo.file.read(MAX_PHOTO_BYTES + 1)
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="The photo is too large.")
    kind = next((mime for magic, mime in _PHOTO_TYPES.items() if data.startswith(magic)), None)
    if kind is None:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail="Please use a JPEG or PNG photo.")
    got = service.ask(db, feature="photo", user=user, patient=patient, system=tasks.READ_STRIP, text="Read the label in this photo.", answer_type=tasks.StripLabel, photo=Photo(kind, data))
    db.commit()
    if got.value is None:
        return {"label": None, "why": got.why}
    label = got.value
    if not label.readable or not (label.brand or label.ingredients):
        return {"label": None, "why": "unreadable"}
    month, year = label.expiry_month, label.expiry_year
    known = month in range(1, 13) and year in range(2000, 2101)
    return {
        "label": {
            "name": (label.brand or label.ingredients[0])[:160], "ingredients": [i[:160] for i in label.ingredients[:8]], "strength": (label.strength or "")[:80] or None,
            "expiry_month": month if known else None, "expiry_year": year if known else None,
        },
        "engine": got.engine, "why": None,
    }


@router.post("/strip-check")
def check_strip(payload: StripCheck, user: User = Depends(patient_only), db: Session = Depends(get_db)):
    patient = _own_patient(db, user)
    medicines = [{"name": m["name"], "dosage": m["item"].dosage} for m in _medicines(db, patient)]
    allergies = [a for (a,) in db.query(Allergy.allergen).filter(Allergy.patient_id == patient.id, Allergy.is_active.is_(True))]
    remedies = [k for (k,) in db.query(RemedyLog.remedy_key).filter(RemedyLog.patient_id == patient.id, RemedyLog.status == "active", RemedyLog.remedy_key.is_not(None))]
    expiry = (payload.expiry_month, payload.expiry_year) if payload.expiry_month and payload.expiry_year else None
    return strip.judge(
        name=payload.name, ingredients=payload.ingredients, strength=payload.strength or payload.name, expiry=expiry,
        medicines=medicines, allergies=allergies, remedies=remedies, today=_today(),
    )
