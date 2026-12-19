"""Care Loop endpoints: say-it-back, Remedy Guard, check-in, side-effect links, Care Pulse and community radar."""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.ai import service, tasks
from app.api.features import _active_items, _aware, _doctor_names, _notify, _own_patient, compute_adherence, derive_slots
from app.care import pulse, radar, teachback
from app.care.language import SYMPTOMS, find_symptoms, hear_check_in, hear_instructions
from app.care.remedies import REMEDIES, check_new_medicine, check_remedy, display_drug, find_remedies, worst
from app.care.side_effects import find_links
from app.database.session import get_db
from app.models.care_loop import CommunityAdvisory, CommunityDailyCount, RemedyLog, TeachBackSession
from app.models.clinical import Allergy, Diagnosis, Medication, Prescription, PrescriptionItem, VitalMeasurement
from app.models.enums import UserRole
from app.models.features import DiseasePreventionGuide, MedicationDoseLog, SymptomLog
from app.models.organization import Doctor, Patient
from app.models.user import User
from app.schemas.care_loop import AdvisoryCreate, RemedyCreate, SafetyCheckRequest, Spoken, TeachBackAnswer, TeachBackStart
from app.security.permissions import (
    assert_patient_access,
    authorised_patient_ids_for_doctor,
    care_team_doctor_user_ids,
    get_client_ip,
    get_current_user,
    require_roles,
    require_verified_doctor,
)
from app.services.audit import log_audit_event

router = APIRouter(tags=["Care Loop"])

RECHECK_AFTER_DAYS = 14


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _today() -> date:
    return _now().date()


def _audit(db: Session, request: Request, user: User, patient_id, event: str, resource_id, action: str, **metadata) -> None:
    log_audit_event(
        db, actor_user_id=user.id, actor_role=user.role, patient_id=patient_id, event_type=event, resource_type=event,
        resource_id=resource_id, action=action, outcome="success", ip_address=get_client_ip(request), metadata=metadata or None,
    )


def _alert_care_team(db: Session, patient_id, title: str, preview: str, url: str) -> int:
    doctors = care_team_doctor_user_ids(db, patient_id)
    for uid in doctors:
        _notify(db, uid, "care_loop", title, preview, url)
    return len(doctors)


# ---------------------------------------------------------------- shared reads


def _medicines(db: Session, patient: Patient) -> list[dict]:
    """Active prescription lines with the day the patient really started (an amended prescription keeps the first start)."""
    started: dict[str, date] = {}
    for name, start in db.query(Medication.medication_name, Medication.start_date).filter(Medication.patient_id == patient.id):
        key = display_drug(name).lower()
        started[key] = min(start, started.get(key, start))
    out = []
    for rx, item in _active_items(db, patient.id, _today()):
        first = started.get(display_drug(item.medication_name).lower(), rx.created_at.date())
        out.append({"id": str(item.id), "name": item.medication_name, "start": min(first, rx.created_at.date()), "side_effects": item.side_effects, "item": item, "rx": rx})
    return out


def _side_effect_links(db: Session, patient: Patient, meds: list[dict]) -> list[dict]:
    if not meds:
        return []
    logs = (
        db.query(SymptomLog)
        .filter(SymptomLog.patient_id == patient.id, SymptomLog.created_at >= _now() - timedelta(days=120))
        .all()
    )
    symptoms = [
        {"id": str(s.id), "text": s.symptom, "onset": s.onset_date or s.created_at.date(), "severity": s.severity, "status": s.status}
        for s in logs
    ]
    return find_links(meds, symptoms)


def _conditions(db: Session, patient: Patient) -> list[str]:
    return [n for (n,) in db.query(Diagnosis.condition_name).filter(Diagnosis.patient_id == patient.id, Diagnosis.clinical_status == "active")]


def _remedies(db: Session, patient: Patient, meds: list[dict], *, include_stopped: bool = False) -> list[dict]:
    q = db.query(RemedyLog).filter(RemedyLog.patient_id == patient.id)
    if not include_stopped:
        q = q.filter(RemedyLog.status == "active")
    names, conditions = [m["name"] for m in meds], _conditions(db, patient)
    out = []
    for r in q.order_by(desc(RemedyLog.created_at)).limit(100):
        flags = check_remedy(r.remedy_key, names, conditions) if r.status == "active" else []
        out.append({
            "id": str(r.id),
            "name": r.name,
            "known_as": REMEDIES[r.remedy_key]["label"] if r.remedy_key else None,
            "how_taken": r.how_taken,
            "status": r.status,
            "created_at": r.created_at.isoformat(),
            "flags": flags,
            "severity": worst(flags),
        })
    return out


# ---------------------------------------------------------------- say-it-back


def _expected(item: PrescriptionItem) -> dict:
    return teachback.expected_from(item, derive_slots(item.frequency, item.timing_slots))


def _session_view(s: TeachBackSession, item: PrescriptionItem, heard: dict | None = None) -> dict:
    expected, drug = _expected(item), display_drug(item.medication_name)
    topics, pending = [], []
    for topic in expected:
        r = s.results.get(topic)
        settled = teachback.is_settled(r)
        if not settled:
            pending.append(topic)
        wrong_before = bool(r) and r["status"] != "understood"
        topics.append({
            "topic": topic,
            "critical": topic in teachback.CRITICAL,
            "status": r["status"] if r else "open",
            "via": r["via"] if r else None,
            "first_said": teachback.describe_answer(topic, r["first_said"]) if r else None,
            # The right answer is only sent once the patient has answered
            "teach": teachback.teach(topic, expected, drug) if wrong_before else None,
        })
    pending.sort(key=lambda t: (s.results.get(t, {}).get("status") != "reteach", list(expected).index(t)))
    attempt = s.results.get(pending[0], {}).get("attempts", 0) if pending else 0
    return {
        "id": str(s.id),
        "prescription_item_id": str(item.id),
        "medicine": drug,
        "dosage": item.dosage,
        "status": s.status,
        "said": heard or (hear_instructions(s.said_text) if s.said_text else None),
        "topics": topics,
        "next_question": teachback.build_question(pending[0], expected, drug, f"{s.id}:{attempt}") if pending and s.status != "completed" else None,
        "first_try_percent": s.first_try_percent,
        "final_percent": s.final_percent,
        "needs_attention": s.needs_attention,
        "completed_at": s.completed_at.isoformat() if s.completed_at else None,
    }


def _own_session(db: Session, patient: Patient, session_id: uuid.UUID) -> tuple[TeachBackSession, PrescriptionItem]:
    s = db.get(TeachBackSession, session_id)
    if not s or s.patient_id != patient.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This check was not found.")
    return s, db.get(PrescriptionItem, s.prescription_item_id)


def _finish_if_settled(db: Session, request: Request, user: User, s: TeachBackSession, item: PrescriptionItem) -> None:
    expected = _expected(item)
    if not all(teachback.is_settled(s.results.get(t)) for t in expected):
        return
    summary = teachback.summarise(s.results, expected)
    s.status, s.completed_at = "completed", _now()
    s.first_try_percent, s.final_percent, s.needs_attention = summary["first_try_percent"], summary["final_percent"], summary["needs_attention"]
    if s.needs_attention:
        _alert_care_team(db, s.patient_id, "A patient needs a medicine explained again", "A say-it-back check found a misunderstanding. Sign in to see it.", "/doctor")
    _audit(db, request, user, s.patient_id, "teach_back", s.id, "complete_teach_back", needs_attention=s.needs_attention)


def _understanding(db: Session, patient: Patient, meds: list[dict]) -> list[dict]:
    """Latest say-it-back result for every active medicine."""
    ids = [m["item"].id for m in meds]
    sessions: dict = defaultdict(list)
    if ids:
        for s in db.query(TeachBackSession).filter(TeachBackSession.patient_id == patient.id, TeachBackSession.prescription_item_id.in_(ids)).order_by(desc(TeachBackSession.created_at)):
            sessions[s.prescription_item_id].append(s)
    out = []
    for m in meds:
        item, mine = m["item"], sessions[m["item"].id]
        expected = _expected(item)
        if not expected:
            continue
        done = next((s for s in mine if s.status == "completed"), None)
        open_one = next((s for s in mine if s.status != "completed"), None)
        requested = bool(open_one and open_one.requested_by_doctor_id)
        stale = bool(done) and _aware(done.completed_at) < _now() - timedelta(days=RECHECK_AFTER_DAYS)
        out.append({
            "prescription_item_id": str(item.id),
            "medicine": display_drug(item.medication_name),
            "dosage": item.dosage,
            "instruction": teachback.instruction_sentence(item, derive_slots(item.frequency, item.timing_slots)),
            "state": "requested" if requested else "due" if done is None or stale else "done",
            "last": _session_view(done, item) if done else None,
        })
    return out


@router.get("/teach-back/me")
def my_teach_backs(user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    patient = _own_patient(db, user)
    return _understanding(db, patient, _medicines(db, patient))


@router.post("/teach-back/start", status_code=status.HTTP_201_CREATED)
def start_teach_back(payload: TeachBackStart, user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    patient = _own_patient(db, user)
    item = next((m["item"] for m in _medicines(db, patient) if m["item"].id == payload.prescription_item_id), None)
    if not item or not _expected(item):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This medicine is not part of an active prescription.")
    s = (
        db.query(TeachBackSession)
        .filter(TeachBackSession.patient_id == patient.id, TeachBackSession.prescription_item_id == item.id, TeachBackSession.status != "completed")
        .order_by(desc(TeachBackSession.created_at))
        .first()
    )
    if not s:
        s = TeachBackSession(patient_id=patient.id, prescription_item_id=item.id, results={}, is_demo=patient.is_demo)
        db.add(s)
    s.status = "in_progress"
    db.commit()
    db.refresh(s)
    return _session_view(s, item)


@router.post("/teach-back/{session_id}/say")
def say_it_back(session_id: uuid.UUID, payload: Spoken, request: Request, user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    patient = _own_patient(db, user)
    s, item = _own_session(db, patient, session_id)
    if s.status == "completed" or s.results:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This check already has answers. Please continue with the questions.")
    heard = hear_instructions(payload.text)
    by_rules = set(teachback.compare(_expected(item), heard))
    # The AI is not told what the prescription says, and can only add what it can quote
    got = service.ask(db, feature="listening", user=user, patient=patient, system=tasks.LISTEN_INSTRUCTIONS, text=f"<patient_words>{heard['text']}</patient_words>", answer_type=tasks.HeardInstructions)
    added = tasks.merge_instructions(heard, got.value) if got.value else 0
    results: dict = {}
    for topic, r in teachback.compare(_expected(item), heard).items():
        results = teachback.record(results, topic, r["ok"], r["said"], "voice" if topic in by_rules else "ai")
    s.said_text, s.results, s.status = heard["text"], results, "in_progress"
    _finish_if_settled(db, request, user, s, item)
    db.commit()
    db.refresh(s)
    return {**_session_view(s, item, heard), "engine": got.engine if added else None}


@router.post("/teach-back/{session_id}/answer")
def answer_teach_back(session_id: uuid.UUID, payload: TeachBackAnswer, request: Request, user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    patient = _own_patient(db, user)
    s, item = _own_session(db, patient, session_id)
    expected = _expected(item)
    if s.status == "completed" or payload.topic not in expected or teachback.is_settled(s.results.get(payload.topic)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This question has already been settled.")
    offered = {o["id"] for o in teachback.build_question(payload.topic, expected, "", "")["options"]}
    if payload.option_id not in offered:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="That is not one of the choices.")
    correct = payload.option_id == teachback.right_option(payload.topic, expected)
    s.results = teachback.record(s.results, payload.topic, correct, payload.option_id, "question")
    _finish_if_settled(db, request, user, s, item)
    db.commit()
    db.refresh(s)
    return {**_session_view(s, item), "answered": payload.topic, "correct": correct}


@router.post("/patients/{patient_id}/teach-back-request", status_code=status.HTTP_201_CREATED)
def request_teach_back(
    patient_id: uuid.UUID, payload: TeachBackStart, request: Request,
    doctor: Doctor = Depends(require_verified_doctor), user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=True)
    item = next((m["item"] for m in _medicines(db, patient) if m["item"].id == payload.prescription_item_id), None)
    if not item:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This medicine is not part of an active prescription.")
    existing = (
        db.query(TeachBackSession)
        .filter(TeachBackSession.patient_id == patient.id, TeachBackSession.prescription_item_id == item.id, TeachBackSession.status != "completed")
        .first()
    )
    if existing and existing.requested_by_doctor_id:
        return {"status": "already_requested"}
    s = existing or TeachBackSession(patient_id=patient.id, prescription_item_id=item.id, results={}, status="requested", is_demo=patient.is_demo)
    s.requested_by_doctor_id = doctor.id
    db.add(s)
    db.flush()
    _notify(db, patient.user_id, "care_loop", "Your doctor asks you to say it back", "Please take one minute to check a medicine.", "/patient/say-it-back")
    _audit(db, request, user, patient.id, "teach_back", s.id, "request_teach_back")
    db.commit()
    return {"status": "requested"}


DEMO_ITEM = PrescriptionItem(medication_name="Amlodipine", dosage="5 mg", frequency="Once daily", duration_days=30, food_timing="after_food", timing_slots=["morning"])


@router.post("/public/say-it-back")
def public_say_it_back(payload: Spoken):
    """Try-it box on the landing page: a fixed sample prescription, no account, nothing stored."""
    expected = _expected(DEMO_ITEM)
    heard = hear_instructions(payload.text)
    results = teachback.compare(expected, heard)
    return {
        "heard": heard,
        "topics": [
            {
                "topic": t,
                "status": "open" if t not in results else "understood" if results[t]["ok"] else "reteach",
                "said": teachback.describe_answer(t, results[t]["said"]) if t in results else None,
                "teach": teachback.teach(t, expected, "Amlodipine") if t in results and not results[t]["ok"] else None,
            }
            for t in ("timing", "food", "duration", "missed_dose", "stopping")
        ],
    }


# ---------------------------------------------------------------- Remedy Guard


@router.get("/remedies/me")
def my_remedies(user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    patient = _own_patient(db, user)
    return {
        "remedies": _remedies(db, patient, _medicines(db, patient), include_stopped=True),
        "suggestions": [{"key": k, "label": v["label"]} for k, v in REMEDIES.items()],
    }


@router.post("/remedies", status_code=status.HTTP_201_CREATED)
def add_remedy(payload: RemedyCreate, request: Request, user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    patient = _own_patient(db, user)
    name = payload.name.strip()
    key = next(iter(find_remedies(name)), None)
    same = db.query(RemedyLog).filter(RemedyLog.patient_id == patient.id, RemedyLog.status == "active")
    if any(r.name.lower() == name.lower() or (key and r.remedy_key == key) for r in same):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This remedy is already on your list.")
    log = RemedyLog(patient_id=patient.id, name=name, remedy_key=key, how_taken=(payload.how_taken or "").strip() or None, is_demo=patient.is_demo)
    db.add(log)
    db.flush()
    view = next(r for r in _remedies(db, patient, _medicines(db, patient)) if r["id"] == str(log.id))
    told = 0
    if view["severity"] in ("avoid", "stop"):
        told = _alert_care_team(db, patient.id, "A home remedy may clash with a medicine", "A patient in your care reported a remedy that needs review. Sign in to see it.", "/doctor")
    _audit(db, request, user, patient.id, "remedy_log", log.id, "log_remedy", severity=view["severity"], doctors_notified=told)
    db.commit()
    return {**view, "doctors_notified": told}


@router.post("/remedies/{remedy_id}/stop")
def stop_remedy(remedy_id: uuid.UUID, request: Request, user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    patient = _own_patient(db, user)
    log = db.get(RemedyLog, remedy_id)
    if not log or log.patient_id != patient.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Remedy not found.")
    log.status, log.stopped_at = "stopped", _now()
    _audit(db, request, user, patient.id, "remedy_log", log.id, "stop_remedy")
    db.commit()
    return {"id": str(log.id), "status": log.status}


@router.post("/patients/{patient_id}/safety-check")
def prescribing_safety_check(patient_id: uuid.UUID, payload: SafetyCheckRequest, request: Request, doctor: Doctor = Depends(require_verified_doctor), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Runs while the doctor types: allergies, active medicines and the remedies the patient has disclosed."""
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    meds = _medicines(db, patient)
    active = [m["name"] for m in meds if m["rx"].id != payload.replaces_prescription_id]
    allergies = [a for (a,) in db.query(Allergy.allergen).filter(Allergy.patient_id == patient.id, Allergy.is_active.is_(True))]
    remedies = [k for (k,) in db.query(RemedyLog.remedy_key).filter(RemedyLog.patient_id == patient.id, RemedyLog.status == "active", RemedyLog.remedy_key.is_not(None))]
    flags: list[dict] = []
    for i, item in enumerate(payload.items):
        others = [o.medication_name for o in payload.items[:i]]
        flags += check_new_medicine(item.medication_name, item.dosage, active + others, allergies, remedies)
    links = _side_effect_links(db, patient, meds)
    return {"flags": flags, "severity": worst(flags), "checked": {"medicines": len(active), "allergies": len(allergies), "remedies": len(remedies)}, "possible_side_effects": [l for l in links if l["status"] == "open"]}


# ---------------------------------------------------------------- check-in & side effects


@router.post("/check-in/parse")
def parse_check_in(payload: Spoken, user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    """Understands a spoken or typed check-in. Nothing is saved until the patient confirms it."""
    heard = hear_check_in(payload.text)
    got = service.ask(db, feature="listening", user=user, patient=_own_patient(db, user), system=tasks.LISTEN_CHECK_IN, text=f"<patient_words>{heard['text']}</patient_words>", answer_type=tasks.HeardSymptoms)
    added = tasks.merge_symptoms(heard, got.value) if got.value else 0
    db.commit()
    onset = heard["onset_days_ago"]
    return {
        **heard,
        "engine": got.engine if added else None,
        "onset_date": (_today() - timedelta(days=onset)).isoformat() if onset is not None else None,
        "remedies": [{"key": k, "label": REMEDIES[k]["label"]} for k in find_remedies(payload.text)],
    }


@router.get("/side-effects/me")
def my_side_effect_links(user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    patient = _own_patient(db, user)
    return _side_effect_links(db, patient, _medicines(db, patient))


# ---------------------------------------------------------------- overview for the patient and the doctor


def _facts(db: Session, patient: Patient, meds: list[dict], understanding: list[dict], remedies: list[dict], links: list[dict]) -> list[dict]:
    facts: list[dict] = []
    open_logs = (
        db.query(SymptomLog)
        .filter(SymptomLog.patient_id == patient.id, SymptomLog.status == "open", SymptomLog.triage_level.in_(["attention", "urgent", "emergency"]))
        .all()
    )
    if open_logs:
        rank = ["attention", "urgent", "emergency"]
        top = max(open_logs, key=lambda l: (rank.index(l.triage_level), _aware(l.created_at)))
        facts.append({"code": f"open_{top.triage_level}", "params": {"symptom": top.symptom, "severity": top.severity, "count": len(open_logs)}})
    live = [l for l in links if l["status"] == "open"]
    if live:
        facts.append({"code": "possible_side_effect", "params": {"symptom": live[0]["symptom"], "medicine": live[0]["medicine"], "days": live[0]["days_after_start"]}})
    for u in understanding:
        last = u["last"]
        if not last:
            continue
        missed = [t["topic"] for t in last["topics"] if t["status"] == "needs_help"]
        risky = [t["topic"] for t in last["topics"] if t["critical"] and t["status"] == "retaught"]
        if missed:
            facts.append({"code": "not_understood", "params": {"medicine": u["medicine"], "topic": missed[0]}})
        elif risky:
            facts.append({"code": "critical_retaught", "params": {"medicine": u["medicine"], "topic": risky[0]}})
    for r in remedies:
        if r["severity"] in ("avoid", "caution"):
            facts.append({"code": f"remedy_{r['severity']}", "params": {"remedy": r["known_as"] or {"en": r["name"]}, "medicine": r["flags"][0]["against"]}})
    adherence = compute_adherence(db, patient.id, 7)["overall_percent"]
    if adherence is not None:
        last_dose = db.query(func.max(MedicationDoseLog.dose_date)).filter(MedicationDoseLog.patient_id == patient.id).scalar()
        oldest = min((m["start"] for m in meds), default=_today())
        quiet = (_today() - (last_dose or oldest)).days
        if quiet >= 3:
            facts.append({"code": "silent", "params": {"days": quiet}})
        elif adherence < 50:
            facts.append({"code": "adherence_low", "params": {"percent": adherence}})
        elif adherence < 80:
            facts.append({"code": "adherence_partial", "params": {"percent": adherence}})
    bp = (
        db.query(VitalMeasurement)
        .filter(VitalMeasurement.patient_id == patient.id, VitalMeasurement.systolic_bp.is_not(None))
        .order_by(desc(VitalMeasurement.measured_at))
        .first()
    )
    if bp:
        reading = {"reading": f"{bp.systolic_bp}/{bp.diastolic_bp or '?'}"}
        if bp.systolic_bp >= 180 or (bp.diastolic_bp or 0) >= 120:
            facts.append({"code": "bp_very_high", "params": reading})
        elif bp.systolic_bp >= 140 or (bp.diastolic_bp or 0) >= 90:
            facts.append({"code": "bp_high", "params": reading})
    return facts


def _loop(db: Session, patient: Patient) -> dict:
    meds = _medicines(db, patient)
    understanding = _understanding(db, patient, meds)
    remedies = _remedies(db, patient, meds)
    links = _side_effect_links(db, patient, meds)
    return {"understanding": understanding, "remedies": remedies, "side_effects": links, "pulse": pulse.score(_facts(db, patient, meds, understanding, remedies, links))}


@router.get("/care-loop/me")
def my_care_loop(user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    patient = _own_patient(db, user)
    loop = _loop(db, patient)
    loop.pop("pulse")  # a work-queue tool for doctors; patients see the facts themselves, not a score
    last = db.query(SymptomLog).filter(SymptomLog.patient_id == patient.id).order_by(desc(SymptomLog.created_at)).first()
    reply = (
        db.query(SymptomLog)
        .filter(SymptomLog.patient_id == patient.id, SymptomLog.doctor_response.is_not(None))
        .order_by(desc(SymptomLog.reviewed_at))
        .first()
    )
    waiting = db.query(SymptomLog).filter(SymptomLog.patient_id == patient.id, SymptomLog.status == "open").count()
    return {
        **loop,
        "last_check_in": {"symptom": last.symptom, "at": last.created_at.isoformat()} if last else None,
        "last_reply": {
            "symptom": reply.symptom, "text": reply.doctor_response, "at": reply.reviewed_at.isoformat(),
            "doctor": _doctor_names(db, {reply.reviewed_by_doctor_id}).get(reply.reviewed_by_doctor_id),
        } if reply else None,
        "waiting_for_reply": waiting,
        "advisories": _advisories(db, patient.district),
    }


@router.get("/patients/{patient_id}/care-loop")
def patient_care_loop(patient_id: uuid.UUID, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    _audit(db, request, user, patient.id, "patient_ehr", patient.id, "view_care_loop")
    db.commit()
    return _loop(db, patient)


@router.get("/doctors/me/care-pulse")
def care_pulse(doctor: Doctor = Depends(require_verified_doctor), db: Session = Depends(get_db)):
    ids = authorised_patient_ids_for_doctor(db, doctor)
    if not ids:
        return []
    out = []
    for patient, person in db.query(Patient, User).join(User, Patient.user_id == User.id).filter(Patient.id.in_(ids)):
        out.append({
            "patient_id": str(patient.id),
            "name": person.full_name,
            "medical_record_number": patient.medical_record_number,
            "age": (_today() - patient.date_of_birth).days // 365 if patient.date_of_birth else None,
            "sex": patient.biological_sex,
            "district": patient.district,
            "language": person.preferred_language,
            **_loop(db, patient)["pulse"],
        })
    out.sort(key=lambda p: (-p["score"], p["name"]))
    return out


# ---------------------------------------------------------------- community radar


def _advisories(db: Session, district: str | None, *, everywhere: bool = False) -> list[dict]:
    if district is None and not everywhere:
        return []
    q = db.query(CommunityAdvisory, DiseasePreventionGuide).join(DiseasePreventionGuide, CommunityAdvisory.guide_id == DiseasePreventionGuide.id)
    q = q.filter(CommunityAdvisory.expires_at > _now(), DiseasePreventionGuide.status == "approved")
    if not everywhere:
        q = q.filter(CommunityAdvisory.district == district)
    rows = q.order_by(desc(CommunityAdvisory.created_at)).all()
    names = _doctor_names(db, {a.published_by_doctor_id for a, _ in rows})
    return [
        {
            "id": str(a.id), "district": a.district, "syndrome": a.syndrome, "guide_slug": g.slug, "guide_name": g.disease_name,
            "steps": g.prevention_steps, "published_by": names.get(a.published_by_doctor_id), "created_at": a.created_at.isoformat(),
        }
        for a, g in rows
    ]


def _radar_cells(db: Session) -> dict[tuple[str, str], dict[date, int]]:
    since = _today() - timedelta(days=34)
    cells: dict[tuple[str, str], dict[date, int]] = defaultdict(lambda: defaultdict(int))
    for c in db.query(CommunityDailyCount).filter(CommunityDailyCount.day >= since):
        cells[(c.district, c.syndrome)][c.day] += c.count
    # Live reports are added on top: each patient counts once per district, illness group and day
    seen = set()
    live = (
        db.query(SymptomLog.patient_id, SymptomLog.symptom, SymptomLog.created_at, Patient.district)
        .join(Patient, SymptomLog.patient_id == Patient.id)
        .filter(SymptomLog.created_at >= _now() - timedelta(days=35), Patient.district.is_not(None))
    )
    for pid, symptom, created, district in live:
        for syndrome in radar.syndromes_of(find_symptoms(symptom)):
            key = (pid, district, syndrome, created.date())
            if key not in seen:
                seen.add(key)
                cells[(district, syndrome)][created.date()] += 1
    return cells


@router.get("/community/radar")
def community_radar(user: User = Depends(require_roles(UserRole.DOCTOR, UserRole.HOSPITAL_ADMIN, UserRole.ADMIN)), db: Session = Depends(get_db)):
    guides = {g.slug: g for g in db.query(DiseasePreventionGuide).filter(DiseasePreventionGuide.slug.in_([s["guide"] for s in radar.SYNDROMES.values()]))}
    cells = []
    for (district, syndrome), daily in _radar_cells(db).items():
        guide = guides.get(radar.SYNDROMES[syndrome]["guide"])
        cells.append({
            "district": district, "syndrome": syndrome, **radar.assess(daily, _today()),
            "guide": {"slug": guide.slug, "name": guide.disease_name, "status": guide.status} if guide else None,
        })
    cells.sort(key=lambda c: (c["status"] != "rising", -(c["ratio"] or 0), c["district"]))
    return {
        "cells": cells,
        "min_cell": radar.MIN_CELL,
        "includes_demo_data": db.query(CommunityDailyCount).filter(CommunityDailyCount.is_demo.is_(True)).first() is not None,
        "advisories": _advisories(db, None, everywhere=True),
    }


@router.post("/community/advisories", status_code=status.HTTP_201_CREATED)
def publish_advisory(payload: AdvisoryCreate, request: Request, doctor: Doctor = Depends(require_verified_doctor), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """A person decides, never the detector: a verified doctor publishes, and only with an approved guide."""
    daily = _radar_cells(db).get((payload.district, payload.syndrome), {})
    if radar.assess(daily, _today())["status"] != "rising":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="There is no unusual rise in this district right now.")
    guide = db.query(DiseasePreventionGuide).filter(DiseasePreventionGuide.slug == radar.SYNDROMES[payload.syndrome]["guide"], DiseasePreventionGuide.status == "approved").first()
    if not guide:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The matching prevention guide must be approved by a doctor first.")
    active = db.query(CommunityAdvisory).filter(CommunityAdvisory.district == payload.district, CommunityAdvisory.syndrome == payload.syndrome, CommunityAdvisory.expires_at > _now()).first()
    if active:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A notice for this district is already active.")
    advisory = CommunityAdvisory(district=payload.district, syndrome=payload.syndrome, guide_id=guide.id, published_by_doctor_id=doctor.id, expires_at=_now() + timedelta(days=14))
    db.add(advisory)
    db.flush()
    people = db.query(Patient.user_id).filter(Patient.district == payload.district).all()
    for (uid,) in people:
        _notify(db, uid, "community", "Health notice for your district", "A doctor shared prevention steps for your area.", "/patient")
    _audit(db, request, user, None, "community_advisory", advisory.id, "publish_advisory", district=payload.district, syndrome=payload.syndrome, notified=len(people))
    db.commit()
    return {"id": str(advisory.id), "notified": len(people)}
