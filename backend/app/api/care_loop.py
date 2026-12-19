"""Care Loop endpoints: prescribing check, check-in, side-effect links, Care Pulse and community radar."""
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
import uuid

from fastapi import APIRouter, Depends, Request
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from app.ai import service, tasks
from app.api.features import _active_items, _aware, _doctor_names, _notify, _own_patient, compute_adherence
from app.care import pulse, radar
from app.care.interactions import check_new_medicine, display_drug, worst
from app.care.language import find_symptoms, hear_check_in
from app.care.side_effects import find_links
from app.database.session import get_db
from app.models.care_loop import CommunityAdvisory, CommunityDailyCount
from app.models.clinical import Allergy, Medication, VitalMeasurement
from app.models.enums import UserRole
from app.models.features import DiseasePreventionGuide, MedicationDoseLog, SymptomLog
from app.models.organization import Doctor, Patient
from app.models.user import User
from app.schemas.care_loop import SafetyCheckRequest, Spoken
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


# ---------------------------------------------------------------- prescribing check


@router.post("/patients/{patient_id}/safety-check")
def prescribing_safety_check(patient_id: uuid.UUID, payload: SafetyCheckRequest, request: Request, doctor: Doctor = Depends(require_verified_doctor), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Runs while the doctor types: allergies and active medicines."""
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    meds = _medicines(db, patient)
    active = [m["name"] for m in meds if m["rx"].id != payload.replaces_prescription_id]
    allergies = [a for (a,) in db.query(Allergy.allergen).filter(Allergy.patient_id == patient.id, Allergy.is_active.is_(True))]
    flags: list[dict] = []
    for i, item in enumerate(payload.items):
        others = [o.medication_name for o in payload.items[:i]]
        flags += check_new_medicine(item.medication_name, item.dosage, active + others, allergies)
    links = _side_effect_links(db, patient, meds)
    return {"flags": flags, "severity": worst(flags), "checked": {"medicines": len(active), "allergies": len(allergies)}, "possible_side_effects": [l for l in links if l["status"] == "open"]}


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
    }


@router.post("/public/check-in")
def public_check_in(payload: Spoken):
    """Try-it box on the landing page: an invented patient who began Amlodipine five days ago. No account, nothing stored."""
    heard = hear_check_in(payload.text)
    medicine = {"id": "demo", "name": "Amlodipine", "start": _today() - timedelta(days=5), "side_effects": None}
    said = {"id": "demo", "text": payload.text, "onset": _today() - timedelta(days=heard["onset_days_ago"] or 0), "severity": heard["severity"] or 0, "status": "open"}
    return {**heard, "link": next(iter(find_links([medicine], [said])), None)}


@router.get("/side-effects/me")
def my_side_effect_links(user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    patient = _own_patient(db, user)
    return _side_effect_links(db, patient, _medicines(db, patient))


# ---------------------------------------------------------------- overview for the patient and the doctor


def _facts(db: Session, patient: Patient, meds: list[dict], links: list[dict]) -> list[dict]:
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
    links = _side_effect_links(db, patient, meds)
    return {"side_effects": links, "pulse": pulse.score(_facts(db, patient, meds, links))}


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
def community_radar(user: User = Depends(require_roles(UserRole.HOSPITAL_ADMIN, UserRole.ADMIN)), db: Session = Depends(get_db)):
    cells = []
    for (district, syndrome), daily in _radar_cells(db).items():
        cells.append({
            "district": district, "syndrome": syndrome, **radar.assess(daily, _today()),
        })
    cells.sort(key=lambda c: (c["status"] != "rising", -(c["ratio"] or 0), c["district"]))
    return {
        "cells": cells,
        "min_cell": radar.MIN_CELL,
        "includes_demo_data": db.query(CommunityDailyCount).filter(CommunityDailyCount.is_demo.is_(True)).first() is not None,
        "advisories": _advisories(db, None, everywhere=True),
    }
