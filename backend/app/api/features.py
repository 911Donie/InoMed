"""MediBridge modules: symptom tracker with doctor alerts, doctor-approved disease prevention library,
medicine schedule & adherence, and necessity-based doctor follow-ups with Google Meet."""
from datetime import date, datetime, timedelta, timezone
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

from app.ai.triage import ADVICE, LEVELS, triage_symptom
from app.database.session import get_db
from app.models.care_and_ai import Notification
from app.models.clinical import Appointment, Prescription, PrescriptionItem
from app.models.enums import PrescriptionStatus, RelationshipStatus, UserRole
from app.models.features import DiseasePreventionGuide, MedicationDoseLog, SymptomLog
from app.models.organization import Doctor, Patient
from app.models.relationship import DoctorPatientRelationship
from app.models.user import User
from app.schemas.features import (
    DoseLogCreate,
    FollowUpCreate,
    PreventionGuideCreate,
    PreventionGuideReview,
    SymptomLogCreate,
    SymptomReview,
)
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
from app.services.meetings import google_meet_configured, provision_meeting

router = APIRouter(tags=["MediBridge: Symptoms, Prevention, Medicines & Follow-ups"])

SLOTS = ["morning", "afternoon", "evening", "night"]


def _aware(dt: datetime) -> datetime:
    """SQLite returns naive datetimes; treat them as UTC so comparisons never mix kinds."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _notify(db: Session, user_id: uuid.UUID, category: str, title: str, preview: str, action_url: str | None = None) -> None:
    # Privacy-safe: titles/previews never include symptom text or clinical details
    db.add(Notification(user_id=user_id, category=category, title=title, message_preview=preview, action_url=action_url))


def _own_patient(db: Session, user: User) -> Patient:
    patient = db.query(Patient).filter(Patient.user_id == user.id).first()
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found.")
    return patient


def _doctor_names(db: Session, ids: set) -> dict:
    ids = {i for i in ids if i}
    if not ids:
        return {}
    rows = db.query(Doctor.id, User.full_name).join(User, Doctor.user_id == User.id).filter(Doctor.id.in_(ids)).all()
    return {i: n for i, n in rows}


# =====================================================================
# SYMPTOM TRACKER
# =====================================================================


def _serialize_symptom(s: SymptomLog, doc_names: dict) -> dict:
    return {
        "id": str(s.id),
        "patient_id": str(s.patient_id),
        "symptom": s.symptom,
        "severity": s.severity,
        "onset_date": s.onset_date.isoformat() if s.onset_date else None,
        "temperature_c": s.temperature_c,
        "notes": s.notes,
        "triage_level": s.triage_level,
        "triage_reasons": s.triage_reasons or [],
        "doctors_notified": s.doctors_notified,
        "status": s.status,
        "doctor_response": s.doctor_response,
        "reviewed_by": doc_names.get(s.reviewed_by_doctor_id),
        "reviewed_at": s.reviewed_at.isoformat() if s.reviewed_at else None,
        "created_at": s.created_at.isoformat(),
    }


@router.post("/symptoms", status_code=status.HTTP_201_CREATED)
def log_symptom(
    payload: SymptomLogCreate,
    request: Request,
    user: User = Depends(require_roles(UserRole.PATIENT)),
    db: Session = Depends(get_db),
):
    patient = _own_patient(db, user)
    triage = triage_symptom(
        db,
        patient_id=patient.id,
        symptom=payload.symptom,
        severity=payload.severity,
        temperature_c=payload.temperature_c,
        notes=payload.notes,
    )

    log = SymptomLog(
        patient_id=patient.id,
        symptom=payload.symptom.strip(),
        severity=payload.severity,
        onset_date=payload.onset_date,
        temperature_c=payload.temperature_c,
        notes=payload.notes,
        triage_level=triage.level,
        triage_reasons=triage.reasons,
        status="open" if triage.notify_doctor else "resolved",
        is_demo=patient.is_demo,
    )
    db.add(log)
    db.flush()

    notified = 0
    if triage.notify_doctor:
        for doc_user_id in care_team_doctor_user_ids(db, patient.id):
            _notify(
                db,
                doc_user_id,
                "symptom_alert",
                f"Symptom alert ({triage.level})",
                "A patient in your care reported a symptom that needs review. Sign in to view details.",
                "/doctor/symptoms",
            )
            notified += 1
    log.doctors_notified = notified

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="symptom_log",
        resource_type="symptom_log",
        resource_id=log.id,
        action=f"log_symptom_{triage.level}",
        outcome="success",
        ip_address=get_client_ip(request),
        metadata={"doctors_notified": notified},
    )
    db.commit()
    db.refresh(log)
    out = _serialize_symptom(log, {})
    out["advice"] = ADVICE[triage.level]
    out["no_care_team"] = triage.notify_doctor and notified == 0
    return out


@router.get("/symptoms/me")
def list_my_symptoms(user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    patient = _own_patient(db, user)
    logs = db.query(SymptomLog).filter(SymptomLog.patient_id == patient.id).order_by(desc(SymptomLog.created_at)).limit(200).all()
    names = _doctor_names(db, {l.reviewed_by_doctor_id for l in logs})
    return [_serialize_symptom(l, names) for l in logs]


@router.get("/patients/{patient_id}/symptoms")
def list_patient_symptoms(
    patient_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    logs = db.query(SymptomLog).filter(SymptomLog.patient_id == patient.id).order_by(desc(SymptomLog.created_at)).limit(200).all()
    names = _doctor_names(db, {l.reviewed_by_doctor_id for l in logs})
    return [_serialize_symptom(l, names) for l in logs]


@router.get("/doctors/me/symptom-alerts")
def list_symptom_alerts(
    include_closed: bool = False,
    doctor: Doctor = Depends(require_verified_doctor),
    db: Session = Depends(get_db),
):
    patient_ids = authorised_patient_ids_for_doctor(db, doctor)
    if not patient_ids:
        return []
    q = db.query(SymptomLog, Patient, User).join(Patient, SymptomLog.patient_id == Patient.id).join(User, Patient.user_id == User.id)
    q = q.filter(SymptomLog.patient_id.in_(patient_ids), SymptomLog.triage_level.in_(LEVELS[1:]))
    if not include_closed:
        q = q.filter(SymptomLog.status == "open")
    rows = q.order_by(desc(SymptomLog.created_at)).limit(200).all()
    names = _doctor_names(db, {s.reviewed_by_doctor_id for s, _, _ in rows})
    rank = {lvl: i for i, lvl in enumerate(LEVELS)}
    out = []
    for s, p, u in rows:
        item = _serialize_symptom(s, names)
        item["patient_name"] = u.full_name
        item["medical_record_number"] = p.medical_record_number
        out.append(item)
    # Newest first, then (stable) open before closed and most serious first
    out.sort(key=lambda x: x["created_at"], reverse=True)
    out.sort(key=lambda x: (x["status"] != "open", -rank[x["triage_level"]]))
    return out


@router.post("/symptoms/{log_id}/review")
def review_symptom(
    log_id: uuid.UUID,
    payload: SymptomReview,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    log = db.get(SymptomLog, log_id)
    if not log:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Symptom entry not found.")
    patient = assert_patient_access(db, user=user, patient_id=log.patient_id, request=request, require_write=True)

    log.status = payload.status
    log.doctor_response = payload.doctor_response.strip()
    log.reviewed_by_doctor_id = doctor.id
    log.reviewed_at = datetime.now(timezone.utc)
    _notify(db, patient.user_id, "symptom_response", "Your doctor responded", "Your doctor reviewed a symptom you reported.", "/patient/symptoms")
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="symptom_review",
        resource_type="symptom_log",
        resource_id=log.id,
        action=f"symptom_{payload.status}",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(log)
    return _serialize_symptom(log, {doctor.id: user.full_name})


# =====================================================================
# DISEASE PREVENTION LIBRARY (doctor-approved)
# =====================================================================


def _serialize_guide(g: DiseasePreventionGuide, names: dict) -> dict:
    return {
        "id": str(g.id),
        "slug": g.slug,
        "category": g.category,
        "disease_name": g.disease_name,
        "summary": g.summary,
        "prevention_steps": g.prevention_steps,
        "warning_signs": g.warning_signs or {},
        "keywords": g.keywords or [],
        "source_citation": g.source_citation,
        "status": g.status,
        "author_name": names.get(g.author_doctor_id),
        "approved_by_name": names.get(g.approved_by_doctor_id),
        "approved_at": g.approved_at.isoformat() if g.approved_at else None,
        "review_notes": g.review_notes,
        "updated_at": g.updated_at.isoformat(),
    }


@router.get("/prevention-guides")
def list_prevention_guides(
    category: str | None = None,
    q: str | None = Query(default=None, max_length=100),
    include_unapproved: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(DiseasePreventionGuide)
    show_all = False
    if include_unapproved and user.role == UserRole.DOCTOR.value:
        doc = db.query(Doctor).filter(Doctor.user_id == user.id).first()
        show_all = bool(doc and doc.verification_status == "approved")
    if not show_all:
        # Patients and everyone else only ever see doctor-approved guidance
        query = query.filter(DiseasePreventionGuide.status == "approved")
    if category:
        query = query.filter(DiseasePreventionGuide.category == category)
    guides = query.order_by(DiseasePreventionGuide.category, DiseasePreventionGuide.slug).all()
    if q:
        term = q.strip().lower()
        guides = [
            g
            for g in guides
            if term in " ".join(
                [*(g.disease_name or {}).values(), *(g.summary or {}).values(), *(g.keywords or []), g.slug]
            ).lower()
        ]
    names = _doctor_names(db, {g.author_doctor_id for g in guides} | {g.approved_by_doctor_id for g in guides})
    return [_serialize_guide(g, names) for g in guides]


@router.post("/prevention-guides", status_code=status.HTTP_201_CREATED)
def create_prevention_guide(
    payload: PreventionGuideCreate,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if db.query(DiseasePreventionGuide).filter(DiseasePreventionGuide.slug == payload.slug).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A guide with this slug already exists.")
    guide = DiseasePreventionGuide(
        slug=payload.slug,
        category=payload.category,
        disease_name=payload.disease_name.model_dump(exclude_none=True),
        summary=payload.summary.model_dump(exclude_none=True),
        prevention_steps=payload.prevention_steps.model_dump(exclude_none=True),
        warning_signs=payload.warning_signs.model_dump(exclude_none=True) if payload.warning_signs else {},
        keywords=[k.strip().lower() for k in payload.keywords if k.strip()],
        source_citation=payload.source_citation,
        status="pending_review",
        author_doctor_id=doctor.id,
    )
    db.add(guide)
    db.flush()
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        event_type="prevention_guide_create",
        resource_type="disease_prevention_guide",
        resource_id=guide.id,
        action="draft_guide",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(guide)
    return _serialize_guide(guide, {doctor.id: user.full_name})


@router.post("/prevention-guides/{guide_id}/review")
def review_prevention_guide(
    guide_id: uuid.UUID,
    payload: PreventionGuideReview,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    guide = db.get(DiseasePreventionGuide, guide_id)
    if not guide:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prevention guide not found.")
    guide.status = payload.decision
    guide.review_notes = payload.review_notes
    if payload.decision == "approved":
        guide.approved_by_doctor_id = doctor.id
        guide.approved_at = datetime.now(timezone.utc)
    else:
        guide.approved_by_doctor_id = None
        guide.approved_at = None
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        event_type="prevention_guide_review",
        resource_type="disease_prevention_guide",
        resource_id=guide.id,
        action=f"guide_{payload.decision}",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(guide)
    names = _doctor_names(db, {guide.author_doctor_id, guide.approved_by_doctor_id})
    return _serialize_guide(guide, names)


# =====================================================================
# MEDICINE SCHEDULE & ADHERENCE
# =====================================================================


def derive_slots(frequency: str, explicit: list[str] | None) -> list[str]:
    """Maps a free-text frequency (e.g. 'Twice daily', 'BD', '1-0-1') to dose slots when the doctor did not set them."""
    if explicit:
        return [s for s in SLOTS if s in explicit]
    f = (frequency or "").lower()
    m = re.search(r"\b([01])\s*-\s*([01])\s*-\s*([01])(?:\s*-\s*([01]))?\b", f)
    if m:
        parts = [p for p in m.groups() if p is not None]
        mapping = ["morning", "afternoon", "night"] if len(parts) == 3 else SLOTS
        slots = [mapping[i] for i, p in enumerate(parts) if p == "1"]
        return slots or ["morning"]
    if any(k in f for k in ("four times", "qid", "4 times")):
        return list(SLOTS)
    if any(k in f for k in ("thrice", "three times", "tds", "tid", "3 times")):
        return ["morning", "afternoon", "night"]
    if any(k in f for k in ("twice", "bd", "bid", "2 times")):
        return ["morning", "night"]
    if any(k in f for k in ("night", "bedtime", "hs")):
        return ["night"]
    if "evening" in f:
        return ["evening"]
    return ["morning"]


def course_start(rx: Prescription, tz_offset_minutes: int = 0) -> date:
    """Day 1 of a prescription on the patient's own calendar (tz_offset_minutes is the browser's getTimezoneOffset())."""
    return (_aware(rx.created_at) - timedelta(minutes=tz_offset_minutes)).date()


def _active_items(
    db: Session, patient_id: uuid.UUID, on: date, tz_offset_minutes: int = 0
) -> list[tuple[Prescription, PrescriptionItem]]:
    rxs = (
        db.query(Prescription)
        .filter(Prescription.patient_id == patient_id, Prescription.status == PrescriptionStatus.ACTIVE.value)
        .all()
    )
    out = []
    for rx in rxs:
        start = course_start(rx, tz_offset_minutes)
        if rx.valid_until and on > rx.valid_until:
            continue
        for item in rx.items:
            if start <= on <= start + timedelta(days=item.duration_days - 1):
                out.append((rx, item))
    return out


@router.get("/medications/schedule")
def medication_schedule(
    on: date | None = None,
    tz_offset_minutes: int = Query(default=0, ge=-840, le=840),
    user: User = Depends(require_roles(UserRole.PATIENT)),
    db: Session = Depends(get_db),
):
    patient = _own_patient(db, user)
    day = on or (datetime.now(timezone.utc) - timedelta(minutes=tz_offset_minutes)).date()
    pairs = _active_items(db, patient.id, day, tz_offset_minutes)
    item_ids = [i.id for _, i in pairs]
    logs = (
        db.query(MedicationDoseLog)
        .filter(MedicationDoseLog.prescription_item_id.in_(item_ids), MedicationDoseLog.dose_date == day)
        .all()
        if item_ids
        else []
    )
    state = {(l.prescription_item_id, l.slot): l.status for l in logs}
    names = _doctor_names(db, {rx.creator_doctor_id for rx, _ in pairs})
    items = []
    for rx, it in pairs:
        slots = derive_slots(it.frequency, it.timing_slots)
        start = course_start(rx, tz_offset_minutes)
        items.append({
            "prescription_item_id": str(it.id),
            "prescription_id": str(rx.id),
            "medication_name": it.medication_name,
            "dosage": it.dosage,
            "frequency": it.frequency,
            "route": it.route,
            "purpose": it.purpose,
            "food_timing": it.food_timing,
            "side_effects": it.side_effects,
            "precautions": it.precautions,
            "special_instructions": it.special_instructions,
            "prescribed_by": names.get(rx.creator_doctor_id),
            "start_date": start.isoformat(),
            "end_date": (start + timedelta(days=it.duration_days - 1)).isoformat(),
            "days_left": (start + timedelta(days=it.duration_days - 1) - day).days + 1,
            "slots": [{"slot": s, "status": state.get((it.id, s), "pending")} for s in slots],
        })
    total = sum(len(i["slots"]) for i in items)
    taken = sum(1 for i in items for s in i["slots"] if s["status"] == "taken")
    return {"date": day.isoformat(), "items": items, "doses_total": total, "doses_taken": taken}


@router.post("/medications/doses", status_code=status.HTTP_201_CREATED)
def record_dose(
    payload: DoseLogCreate,
    user: User = Depends(require_roles(UserRole.PATIENT)),
    db: Session = Depends(get_db),
):
    patient = _own_patient(db, user)
    today = datetime.now(timezone.utc).date()
    day = payload.dose_date or today
    # The client sends its local date; time zones east of UTC are up to one calendar day ahead.
    if day > today + timedelta(days=1) or day < today - timedelta(days=7):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Doses can only be recorded for today or the past 7 days.")
    pair = next(((rx, it) for rx, it in _active_items(db, patient.id, day, payload.tz_offset_minutes) if it.id == payload.prescription_item_id), None)
    if not pair:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="This medicine is not part of an active prescription on that date.")
    if payload.slot not in derive_slots(pair[1].frequency, pair[1].timing_slots):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="That dose time is not part of this prescription.")

    existing = (
        db.query(MedicationDoseLog)
        .filter(
            MedicationDoseLog.prescription_item_id == payload.prescription_item_id,
            MedicationDoseLog.dose_date == day,
            MedicationDoseLog.slot == payload.slot,
        )
        .first()
    )
    if payload.status == "pending":
        if existing:
            db.delete(existing)
    elif existing:
        existing.status = payload.status
        existing.recorded_at = datetime.now(timezone.utc)
    else:
        db.add(
            MedicationDoseLog(
                patient_id=patient.id,
                prescription_item_id=payload.prescription_item_id,
                dose_date=day,
                slot=payload.slot,
                status=payload.status,
            )
        )
    db.commit()
    return {"prescription_item_id": str(payload.prescription_item_id), "date": day.isoformat(), "slot": payload.slot, "status": payload.status}


def compute_adherence(db: Session, patient_id: uuid.UUID, days: int) -> dict:
    today = datetime.now(timezone.utc).date()
    per_item: dict[uuid.UUID, dict] = {}
    for offset in range(days):
        day = today - timedelta(days=offset)
        for _, it in _active_items(db, patient_id, day):
            entry = per_item.setdefault(
                it.id, {"medication_name": it.medication_name, "dosage": it.dosage, "expected": 0, "taken": 0, "skipped": 0}
            )
            entry["expected"] += len(derive_slots(it.frequency, it.timing_slots))
    if per_item:
        logs = (
            db.query(MedicationDoseLog)
            .filter(
                MedicationDoseLog.prescription_item_id.in_(list(per_item.keys())),
                MedicationDoseLog.dose_date > today - timedelta(days=days),
            )
            .all()
        )
        for l in logs:
            per_item[l.prescription_item_id][l.status] += 1
    expected = sum(v["expected"] for v in per_item.values())
    taken = sum(v["taken"] for v in per_item.values())
    return {
        "patient_id": str(patient_id),
        "days": days,
        "overall_percent": round(100 * taken / expected) if expected else None,
        "items": [
            {"prescription_item_id": str(k), **v, "percent": round(100 * v["taken"] / v["expected"]) if v["expected"] else None}
            for k, v in per_item.items()
        ],
    }


@router.get("/patients/{patient_id}/adherence")
def medication_adherence(
    patient_id: uuid.UUID,
    request: Request,
    days: int = Query(default=7, ge=1, le=30),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    return compute_adherence(db, patient.id, days)
def _items_in_force(
    db: Session, patient_id: uuid.UUID, first_day: date, last_day: date, tz_offset_minutes: int = 0
) -> list[tuple[Prescription, PrescriptionItem, date, date]]:
    """Every prescription item with the span of days it was in force, including versions later amended.

    An amended version covers the days up to (not including) the day its successor was issued, so the
    consumption history keeps the doses the patient ticked before the doctor edited the prescription.
    """
    rxs = (
        db.query(Prescription)
        .filter(
            Prescription.patient_id == patient_id,
            Prescription.status.in_([PrescriptionStatus.ACTIVE.value, PrescriptionStatus.AMENDED.value]),
        )
        .all()
    )
    successor_start: dict[uuid.UUID, date] = {}
    for rx in rxs:
        if rx.parent_prescription_id:
            d = course_start(rx, tz_offset_minutes)
            prev = successor_start.get(rx.parent_prescription_id)
            successor_start[rx.parent_prescription_id] = min(prev, d) if prev else d

    out = []
    for rx in rxs:
        start = course_start(rx, tz_offset_minutes)
        cutoff = successor_start.get(rx.id)
        if rx.status == PrescriptionStatus.AMENDED.value and cutoff is None:
            continue
        for item in rx.items:
            end = start + timedelta(days=item.duration_days - 1)
            if rx.valid_until:
                end = min(end, rx.valid_until)
            if cutoff:
                end = min(end, cutoff - timedelta(days=1))
            if end < start or end < first_day or start > last_day:
                continue
            out.append((rx, item, start, end))
    return out


@router.get("/patients/{patient_id}/consumption-report")
def consumption_report(
    patient_id: uuid.UUID,
    request: Request,
    days: int = Query(default=14, ge=1, le=60),
    tz_offset_minutes: int = Query(default=0, ge=-840, le=840),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Day-by-day record of every scheduled dose and whether the patient ticked it.

    A dose left unticked on a finished day counts as missed; today's unticked doses are still pending.
    `tz_offset_minutes` is the browser's getTimezoneOffset(), so "today" matches the patient's calendar.
    """
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    local_now = datetime.now(timezone.utc) - timedelta(minutes=tz_offset_minutes)
    today = local_now.date()
    first_day = today - timedelta(days=days - 1)

    spans = _items_in_force(db, patient.id, first_day, today, tz_offset_minutes)
    item_ids = [it.id for _, it, _, _ in spans]
    logs = (
        db.query(MedicationDoseLog)
        .filter(
            MedicationDoseLog.prescription_item_id.in_(item_ids),
            MedicationDoseLog.dose_date >= first_day,
            MedicationDoseLog.dose_date <= today,
        )
        .all()
        if item_ids
        else []
    )
    state = {(l.prescription_item_id, l.dose_date, l.slot): l for l in logs}

    per_med: dict[str, dict] = {}
    day_rows = []
    for offset in range(days):
        day = today - timedelta(days=offset)
        doses = []
        for rx, it, start, end in spans:
            if not (start <= day <= end):
                continue
            for slot in derive_slots(it.frequency, it.timing_slots):
                log = state.get((it.id, day, slot))
                if log:
                    st = log.status
                else:
                    st = "pending" if day == today else "missed"
                doses.append({
                    "prescription_item_id": str(it.id),
                    "medication_name": it.medication_name,
                    "dosage": it.dosage,
                    "slot": slot,
                    "status": st,
                    "recorded_at": log.recorded_at.isoformat() if log else None,
                })
                key = f"{it.medication_name.strip().lower()}|{it.dosage.strip().lower()}"
                m = per_med.setdefault(key, {
                    "medication_name": it.medication_name,
                    "dosage": it.dosage,
                    "frequency": it.frequency,
                    "expected": 0, "taken": 0, "skipped": 0, "missed": 0, "pending": 0,
                })
                m["expected"] += 1
                m[st] += 1
        order = {s: i for i, s in enumerate(SLOTS)}
        doses.sort(key=lambda d: (d["medication_name"].lower(), order.get(d["slot"], 9)))
        due = [d for d in doses if d["status"] != "pending"]
        taken = sum(1 for d in doses if d["status"] == "taken")
        day_rows.append({
            "date": day.isoformat(),
            "is_today": day == today,
            "expected": len(doses),
            "taken": taken,
            "percent": round(100 * taken / len(due)) if due else None,
            "doses": doses,
        })

    # Only finished doses (not today's pending ones) count towards the score
    finished = [d for r in day_rows for d in r["doses"] if d["status"] != "pending"]
    taken_total = sum(1 for d in finished if d["status"] == "taken")
    streak = 0
    for r in day_rows:
        if r["is_today"] or r["expected"] == 0:
            continue
        if r["taken"] == r["expected"]:
            streak += 1
        else:
            break

    meds = []
    for m in per_med.values():
        due = m["expected"] - m["pending"]
        meds.append({**m, "percent": round(100 * m["taken"] / due) if due else None})
    meds.sort(key=lambda m: m["medication_name"].lower())

    overall = round(100 * taken_total / len(finished)) if finished else None
    if overall is None:
        consistency = "no_data"
    elif overall >= 90:
        consistency = "consistent"
    elif overall >= 70:
        consistency = "mostly_consistent"
    else:
        consistency = "inconsistent"

    pat_user = db.get(User, patient.user_id)
    return {
        "patient_id": str(patient.id),
        "patient_name": pat_user.full_name if pat_user else None,
        "from": first_day.isoformat(),
        "to": today.isoformat(),
        "days": days,
        "overall_percent": overall,
        "consistency": consistency,
        "doses_due": len(finished),
        "doses_taken": taken_total,
        "doses_missed": sum(1 for d in finished if d["status"] == "missed"),
        "doses_skipped": sum(1 for d in finished if d["status"] == "skipped"),
        "full_days_streak": streak,
        "medicines": meds,
        "daily": day_rows,
    }


# =====================================================================
# DOCTOR FOLLOW-UPS (necessity-based, Google Meet)
# =====================================================================


@router.get("/integrations/status")
def integrations_status(user: User = Depends(get_current_user)):
    return {"google_meet_auto": google_meet_configured()}


@router.get("/follow-ups/suggestion")
def follow_up_suggestion(
    patient_id: uuid.UUID,
    request: Request,
    symptom_log_id: uuid.UUID | None = None,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Suggests visit mode & urgency for a follow-up.

    Based on the given symptom report when `symptom_log_id` is passed (e.g. from an alert),
    otherwise on the patient's most serious open report of the last 7 days (newest wins ties).
    """
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    since = datetime.now(timezone.utc) - timedelta(days=7)
    open_logs = (
        db.query(SymptomLog)
        .filter(SymptomLog.patient_id == patient.id, SymptomLog.created_at >= since, SymptomLog.status != "resolved")
        .all()
    )
    worst = max(open_logs, key=lambda l: (LEVELS.index(l.triage_level), _aware(l.created_at)), default=None)
    if symptom_log_id is not None:
        chosen = db.get(SymptomLog, symptom_log_id)
        if chosen is None or chosen.patient_id != patient.id:
            raise HTTPException(status_code=404, detail="Symptom report not found for this patient.")
        worst = chosen
    level = worst.triage_level if worst else "routine"
    table = {
        "emergency": ("in_person", "urgent", 0, "Red-flag symptom reported: advise emergency care now; see in person once stable."),
        "urgent": ("in_person", "urgent", 1, "High-severity or worsening symptom: an in-person examination within 24 hours is advised."),
        "attention": ("teleconsultation", "soon", 3, "Symptom needs review but no red flags: a Google Meet video follow-up within 3 days is reasonable."),
        "routine": ("teleconsultation", "routine", 14, "No concerning symptoms reported: a routine video follow-up is sufficient."),
    }
    mode, priority, within_days, rationale = table[level]
    return {
        "patient_id": str(patient.id),
        "based_on_symptom": {"id": str(worst.id), "symptom": worst.symptom, "triage_level": worst.triage_level} if worst else None,
        "suggested_mode": mode,
        "suggested_priority": priority,
        "within_days": within_days,
        "rationale": rationale,
        "google_meet_auto": google_meet_configured(),
    }


@router.post("/follow-ups", status_code=status.HTTP_201_CREATED)
def schedule_follow_up(
    payload: FollowUpCreate,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=payload.patient_id, request=request, require_write=True)
    start = payload.scheduled_start
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    if start < datetime.now(timezone.utc) - timedelta(minutes=5):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Follow-up time must be in the future.")
    end = start + timedelta(minutes=payload.duration_minutes)
    clash = (
        db.query(Appointment)
        .filter(
            Appointment.doctor_id == doctor.id,
            Appointment.status == "scheduled",
            Appointment.scheduled_start < end,
            Appointment.scheduled_end > start,
        )
        .first()
    )
    if clash:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You already have a visit at that time. Pick a free slot.")

    link, provider = None, None
    if payload.mode == "teleconsultation":
        try:
            meeting = provision_meeting(start, end, manual_link=payload.meet_link)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
        link, provider = meeting.link, meeting.provider

    appt = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        hospital_id=doctor.hospital_id,
        scheduled_start=start,
        scheduled_end=end,
        appointment_type=payload.mode,
        reason=payload.reason,
        is_follow_up=True,
        priority=payload.priority,
        teleconsultation_link=link,
        meeting_provider=provider,
        is_demo=patient.is_demo,
    )
    db.add(appt)
    db.flush()

    if payload.symptom_log_id:
        log = db.get(SymptomLog, payload.symptom_log_id)
        if log and log.patient_id == patient.id and log.status == "open":
            log.status = "acknowledged"
            log.doctor_response = log.doctor_response or f"Follow-up scheduled for {start.strftime('%d %b %Y %H:%M')} UTC."
            log.reviewed_by_doctor_id = doctor.id
            log.reviewed_at = datetime.now(timezone.utc)

    _notify(
        db,
        patient.user_id,
        "appointment",
        "Follow-up scheduled by your doctor",
        "Your doctor scheduled a follow-up. Sign in to see the time and how to join.",
        "/patient/appointments",
    )
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="follow_up_schedule",
        resource_type="appointment",
        resource_id=appt.id,
        action=f"schedule_follow_up_{payload.mode}",
        outcome="success",
        ip_address=get_client_ip(request),
        metadata={"priority": payload.priority, "meeting_provider": provider},
    )
    db.commit()
    return {
        "id": str(appt.id),
        "status": appt.status,
        "appointment_type": appt.appointment_type,
        "priority": appt.priority,
        "teleconsultation_link": appt.teleconsultation_link,
        "meeting_provider": appt.meeting_provider,
        "meeting_link_pending": payload.mode == "teleconsultation" and not link,
    }


# =====================================================================
# NOTIFICATIONS
# =====================================================================


@router.post("/notifications/read-all")
def mark_all_notifications_read(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    updated = (
        db.query(Notification)
        .filter(Notification.user_id == user.id, Notification.is_read.is_(False))
        .update({"is_read": True})
    )
    db.commit()
    return {"updated": updated}
