"""Choose-a-doctor onboarding.

A new patient picks the verified doctor who best suits their consultation need and sends a care request.
The doctor accepts or declines it. Accepting requires booking the first visit, which is always in person;
it also creates the doctor–patient relationship that gives the doctor access to the patient's record.
"""
from datetime import date, datetime, timedelta, timezone
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.care_and_ai import Notification
from app.models.clinical import Allergy, Appointment
from app.models.enums import AppointmentStatus, RelationshipStatus, UserRole, VerificationStatus
from app.models.features import CareRequest, SymptomLog
from app.models.organization import Doctor, Hospital, Patient
from app.models.relationship import DoctorPatientRelationship
from app.models.user import User
from app.schemas.features import CareRequestAccept, CareRequestCreate, CareRequestDecline, IntakeUpdate
from app.security.permissions import (
    assert_patient_access,
    get_client_ip,
    get_current_user,
    require_roles,
    require_verified_doctor,
)
from app.services.audit import log_audit_event

router = APIRouter(tags=["MediBridge: Choose a Doctor & Care Requests"])


# ---------------------------------------------------------------------
# Matching a consultation need to a specialty
# ---------------------------------------------------------------------

# area -> (words in the patient's need, fragments of a doctor's specialisation, display name)
SPECIALTY_AREAS: dict[str, tuple[list[str], list[str], str]] = {
    "general": (
        ["fever", "cold", "cough", "flu", "body pain", "fatigue", "tired", "weakness", "infection", "check", "checkup",
         "vomit", "general", "viral", "காய்ச்சல்", "சளி", "बुखार", "सर्दी", "जुकाम", "कमजोरी"],
        ["general", "family", "internal", "physician", "gp", "medicine"],
        "General medicine",
    ),
    "cardiology": (
        ["heart", "chest", "palpitation", "blood pressure", "bp", "hypertension", "cardiac", "cholesterol",
         "இதய", "இரத்த அழுத்த", "दिल", "हृदय", "ब्लड प्रेशर", "रक्तचाप"],
        ["cardio", "heart"],
        "Cardiology",
    ),
    "endocrinology": (
        ["diabetes", "sugar", "thyroid", "hormone", "insulin", "obesity", "weight", "hba1c",
         "சர்க்கரை", "நீரிழிவு", "தைராய்டு", "शुगर", "मधुमेह", "डायबिटीज", "थायराइड"],
        ["endocrin", "diabet", "thyroid"],
        "Diabetes & hormones",
    ),
    "pulmonology": (
        ["breath", "breathing", "asthma", "lung", "wheez", "cough", "tb", "tuberculosis", "ஆஸ்துமா", "மூச்சு", "दमा", "सांस"],
        ["pulmo", "chest", "respir", "lung"],
        "Lungs & breathing",
    ),
    "dermatology": (
        ["skin", "rash", "itch", "acne", "pimple", "hair", "eczema", "psoriasis", "தோல்", "அரிப்பு", "त्वचा", "खुजली", "दाने"],
        ["derma", "skin"],
        "Skin",
    ),
    "orthopaedics": (
        ["bone", "joint", "back pain", "knee", "fracture", "sprain", "shoulder", "neck pain", "arthritis", "spine",
         "மூட்டு", "எலும்பு", "முதுகு வலி", "हड्डी", "जोड़", "घुटना", "कमर दर्द"],
        ["ortho", "bone", "spine"],
        "Bones & joints",
    ),
    "neurology": (
        ["headache", "migraine", "seizure", "fits", "numb", "dizz", "stroke", "memory", "nerve", "paralysis",
         "தலைவலி", "சிரவலி", "सिरदर्द", "चक्कर", "माइग्रेन"],
        ["neuro"],
        "Brain & nerves",
    ),
    "gastroenterology": (
        ["stomach", "abdomen", "abdominal", "acidity", "gastric", "diarrh", "constipat", "liver", "ulcer", "indigestion",
         "வயிற்று", "வயிறு", "पेट", "एसिडिटी", "दस्त", "कब्ज"],
        ["gastro", "hepat", "digest"],
        "Stomach & digestion",
    ),
    "paediatrics": (
        ["child", "baby", "infant", "kid", "son", "daughter", "குழந்தை", "बच्चा", "बच्चे", "शिशु"],
        ["paed", "pedia", "child"],
        "Children",
    ),
    "gynaecology": (
        ["pregnan", "period", "menstru", "pcos", "pcod", "uterus", "gyn", "கர்ப்ப", "மாதவிடாய்", "गर्भ", "मासिक", "पीरियड"],
        ["gyn", "obst", "women"],
        "Women's health",
    ),
    "ent": (
        ["ear", "nose", "throat", "sinus", "tonsil", "hearing", "காது", "தொண்டை", "कान", "नाक", "गला"],
        ["ent", "otolaryn", "otorhino"],
        "Ear, nose & throat",
    ),
    "ophthalmology": (
        ["eye", "vision", "sight", "cataract", "கண்", "आंख", "आँख", "नज़र"],
        ["ophth", "eye"],
        "Eyes",
    ),
    "psychiatry": (
        ["anxiety", "depress", "stress", "sleep", "insomnia", "mental", "panic", "mood", "மன அழுத்த", "தூக்கம்", "तनाव", "चिंता", "नींद"],
        ["psych", "mental"],
        "Mental health",
    ),
    "nephrology": (
        ["kidney", "urine", "urinary", "stone", "சிறுநீர", "சிறுநீரக", "किडनी", "पेशाब", "पथरी"],
        ["nephro", "uro", "kidney"],
        "Kidney & urinary",
    ),
    "dentistry": (
        ["tooth", "teeth", "dental", "gum", "cavity", "பல்", "दांत", "दाँत"],
        ["dent", "oral"],
        "Teeth",
    ),
}


def _need_areas(need: str) -> dict[str, list[str]]:
    """Specialty areas the need text points at, with the words that matched."""
    text = f" {need.lower()} "
    found: dict[str, list[str]] = {}
    for area, (words, _, _) in SPECIALTY_AREAS.items():
        hits = []
        for w in words:
            # Short Latin words (bp, ent, tb...) must match as whole words; others as substrings/stems
            if re.fullmatch(r"[a-z]{1,3}", w):
                if re.search(rf"\b{re.escape(w)}\b", text):
                    hits.append(w)
            elif w in text:
                hits.append(w)
        if hits:
            found[area] = hits
    return found


def _doctor_areas(specialisation: str) -> set[str]:
    spec = f" {(specialisation or '').lower()} "
    areas = set()
    for area, (_, frags, _) in SPECIALTY_AREAS.items():
        for f in frags:
            if (re.search(rf"\b{re.escape(f)}\b", spec) if len(f) <= 3 else f in spec):
                areas.add(area)
                break
    return areas


def _age(dob: date | None) -> int | None:
    if not dob:
        return None
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _notify(db: Session, user_id: uuid.UUID, category: str, title: str, preview: str, action_url: str | None) -> None:
    # Privacy-safe: no clinical details in notification text
    db.add(Notification(user_id=user_id, category=category, title=title, message_preview=preview, action_url=action_url))


def _own_patient(db: Session, user: User) -> Patient:
    patient = db.query(Patient).filter(Patient.user_id == user.id).first()
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found.")
    return patient


def _active_relationship(db: Session, doctor_id: uuid.UUID, patient_id: uuid.UUID) -> DoctorPatientRelationship | None:
    now = datetime.now(timezone.utc)
    return (
        db.query(DoctorPatientRelationship)
        .filter(
            DoctorPatientRelationship.doctor_id == doctor_id,
            DoctorPatientRelationship.patient_id == patient_id,
            DoctorPatientRelationship.status == RelationshipStatus.ACTIVE.value,
            or_(DoctorPatientRelationship.expires_at.is_(None), DoctorPatientRelationship.expires_at > now),
        )
        .first()
    )


def _doctor_card(db: Session, doc: Doctor, usr: User) -> dict:
    hosp = db.get(Hospital, doc.hospital_id) if doc.hospital_id else None
    return {
        "id": str(doc.id),
        "user_id": str(usr.id),
        "full_name": usr.full_name,
        "specialisation": doc.specialisation,
        "qualifications": doc.qualifications,
        "years_of_experience": doc.years_of_experience,
        "hospital_name": hosp.name if hosp else None,
        "hospital_city": hosp.city if hosp else None,
        "teleconsultation_enabled": doc.teleconsultation_enabled,
    }


def _appointment_brief(appt: Appointment | None) -> dict | None:
    if not appt:
        return None
    return {
        "id": str(appt.id),
        "scheduled_start": _aware(appt.scheduled_start).isoformat(),
        "scheduled_end": _aware(appt.scheduled_end).isoformat(),
        "appointment_type": appt.appointment_type,
        "status": appt.status,
    }


def _serialize_request(db: Session, r: CareRequest, *, for_doctor: bool) -> dict:
    out = {
        "id": str(r.id),
        "status": r.status,
        "consultation_need": r.consultation_need,
        "preliminary_symptoms": r.preliminary_symptoms,
        "observed_symptoms": r.observed_symptoms,
        "doctor_response": r.doctor_response,
        "visit_location": r.visit_location,
        "visit_instructions": r.visit_instructions,
        "created_at": _aware(r.created_at).isoformat(),
        "responded_at": _aware(r.responded_at).isoformat() if r.responded_at else None,
        "first_appointment": _appointment_brief(db.get(Appointment, r.first_appointment_id) if r.first_appointment_id else None),
    }
    if for_doctor:
        p = db.get(Patient, r.patient_id)
        u = db.get(User, p.user_id) if p else None
        out["patient"] = {
            "id": str(r.patient_id),
            "full_name": u.full_name if u else "Unknown",
            "medical_record_number": p.medical_record_number if p else None,
            "biological_sex": p.biological_sex if p else None,
            "age": _age(p.date_of_birth) if p else None,
            "phone_number": u.phone_number if u else None,
        }
    else:
        d = db.get(Doctor, r.doctor_id)
        du = db.get(User, d.user_id) if d else None
        out["doctor"] = _doctor_card(db, d, du) if d and du else None
    return out


# ---------------------------------------------------------------------
# Patient side
# ---------------------------------------------------------------------


@router.get("/doctors/directory")
def doctor_directory(
    need: str | None = Query(default=None, max_length=1000),
    user: User = Depends(require_roles(UserRole.PATIENT)),
    db: Session = Depends(get_db),
):
    """Verified doctors ranked by how well they suit the patient's consultation need."""
    patient = _own_patient(db, user)
    areas = _need_areas(need or "")
    rows = (
        db.query(Doctor, User)
        .join(User, Doctor.user_id == User.id)
        .filter(Doctor.verification_status == VerificationStatus.APPROVED.value)
        .all()
    )
    requests = {
        r.doctor_id: r
        for r in db.query(CareRequest)
        .filter(CareRequest.patient_id == patient.id)
        .order_by(CareRequest.created_at)
        .all()
    }

    results = []
    for doc, usr in rows:
        doc_areas = _doctor_areas(doc.specialisation)
        matched = [a for a in areas if a in doc_areas]
        score = 0.0
        reasons = []
        for a in matched:
            score += 10
            reasons.append({"area": a, "label": SPECIALTY_AREAS[a][2], "matched_words": areas[a][:3]})
        if areas and not matched and "general" in doc_areas:
            score += 4  # a general physician is a sensible first stop for anything
            reasons.append({"area": "general", "label": SPECIALTY_AREAS["general"][2], "matched_words": []})
        score += min(doc.years_of_experience or 0, 30) / 6
        if doc.availability_schedule:
            score += 0.5
        card = _doctor_card(db, doc, usr)
        req = requests.get(doc.id)
        card.update({
            "match_score": round(score, 1),
            "match_reasons": reasons,
            "is_match": bool(matched),
            "my_request_status": req.status if req else None,
            "is_my_doctor": _active_relationship(db, doc.id, patient.id) is not None,
        })
        results.append(card)

    results.sort(key=lambda c: (-c["match_score"], c["full_name"].lower()))
    return {
        "need_areas": [{"area": a, "label": SPECIALTY_AREAS[a][2]} for a in areas],
        "doctors": results,
    }


@router.get("/care/me")
def my_care(user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    """The patient's accepted doctors and every care request they have sent."""
    patient = _own_patient(db, user)
    now = datetime.now(timezone.utc)
    rels = (
        db.query(DoctorPatientRelationship)
        .filter(
            DoctorPatientRelationship.patient_id == patient.id,
            DoctorPatientRelationship.status == RelationshipStatus.ACTIVE.value,
            or_(DoctorPatientRelationship.expires_at.is_(None), DoctorPatientRelationship.expires_at > now),
        )
        .all()
    )
    team = []
    seen = set()
    for r in rels:
        if r.doctor_id in seen:
            continue
        seen.add(r.doctor_id)
        d = db.get(Doctor, r.doctor_id)
        u = db.get(User, d.user_id) if d else None
        if d and u and d.verification_status == VerificationStatus.APPROVED.value:
            team.append({**_doctor_card(db, d, u), "since": _aware(r.granted_at).isoformat()})

    reqs = db.query(CareRequest).filter(CareRequest.patient_id == patient.id).order_by(desc(CareRequest.created_at)).all()
    return {
        "care_team": team,
        "requests": [_serialize_request(db, r, for_doctor=False) for r in reqs],
        "has_pending_request": any(r.status == "pending" for r in reqs),
        "profile": {
            "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
            "biological_sex": patient.biological_sex,
        },
    }


@router.post("/care-requests", status_code=status.HTTP_201_CREATED)
def create_care_request(
    payload: CareRequestCreate,
    request: Request,
    user: User = Depends(require_roles(UserRole.PATIENT)),
    db: Session = Depends(get_db),
):
    patient = _own_patient(db, user)
    doctor = db.get(Doctor, payload.doctor_id)
    if not doctor or doctor.verification_status != VerificationStatus.APPROVED.value:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Choose a verified doctor.")
    if _active_relationship(db, doctor.id, patient.id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This doctor is already caring for you.")
    pending = db.query(CareRequest).filter(CareRequest.patient_id == patient.id, CareRequest.status == "pending").first()
    if pending:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have a request waiting for a doctor's answer. Cancel it to choose a different doctor.",
        )

    if payload.date_of_birth:
        patient.date_of_birth = payload.date_of_birth
    if payload.biological_sex:
        patient.biological_sex = payload.biological_sex

    req = CareRequest(
        patient_id=patient.id,
        doctor_id=doctor.id,
        consultation_need=payload.consultation_need.strip(),
        preliminary_symptoms=(payload.preliminary_symptoms or "").strip() or None,
        status="pending",
    )
    db.add(req)
    db.flush()
    _notify(
        db,
        doctor.user_id,
        "care_request",
        "New patient request",
        "A patient asked to consult you. Review the request to accept or decline it.",
        "/doctor/requests",
    )
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="care_request",
        resource_type="care_request",
        resource_id=req.id,
        action="request_doctor",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(req)
    return _serialize_request(db, req, for_doctor=False)


@router.post("/care-requests/{request_id}/cancel")
def cancel_care_request(
    request_id: uuid.UUID,
    user: User = Depends(require_roles(UserRole.PATIENT)),
    db: Session = Depends(get_db),
):
    patient = _own_patient(db, user)
    req = db.get(CareRequest, request_id)
    if not req or req.patient_id != patient.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found.")
    if req.status != "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only a request that is still waiting can be cancelled.")
    req.status = "cancelled"
    req.responded_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": str(req.id), "status": req.status}


# ---------------------------------------------------------------------
# Doctor side
# ---------------------------------------------------------------------


@router.get("/doctors/me/care-requests")
def list_care_requests(
    status_filter: str | None = Query(default=None, alias="status", pattern="^(pending|accepted|declined|cancelled)$"),
    doctor: Doctor = Depends(require_verified_doctor),
    db: Session = Depends(get_db),
):
    q = db.query(CareRequest).filter(CareRequest.doctor_id == doctor.id)
    if status_filter:
        q = q.filter(CareRequest.status == status_filter)
    reqs = q.order_by(desc(CareRequest.created_at)).limit(200).all()
    out = [_serialize_request(db, r, for_doctor=True) for r in reqs]
    out.sort(key=lambda r: r["status"] != "pending")  # pending first, newest first within each group
    return out


def _get_doctor_request(db: Session, doctor: Doctor, request_id: uuid.UUID) -> CareRequest:
    req = db.get(CareRequest, request_id)
    if not req or req.doctor_id != doctor.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found.")
    if req.status != "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"This request was already {req.status}.")
    return req


@router.post("/care-requests/{request_id}/accept")
def accept_care_request(
    request_id: uuid.UUID,
    payload: CareRequestAccept,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _get_doctor_request(db, doctor, request_id)
    patient = db.get(Patient, req.patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    start = _aware(payload.scheduled_start)
    if start < datetime.now(timezone.utc) - timedelta(minutes=5):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="The first visit must be in the future.")
    end = start + timedelta(minutes=payload.duration_minutes)
    clash = (
        db.query(Appointment)
        .filter(
            Appointment.doctor_id == doctor.id,
            Appointment.status == AppointmentStatus.SCHEDULED.value,
            Appointment.scheduled_start < end,
            Appointment.scheduled_end > start,
        )
        .first()
    )
    if clash:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You already have an appointment at that time.")

    appt = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        hospital_id=doctor.hospital_id,
        scheduled_start=start,
        scheduled_end=end,
        appointment_type="in_person",
        reason=f"First consultation (in person): {req.consultation_need[:400]}",
        is_follow_up=False,
        priority="routine",
        is_demo=patient.is_demo,
    )
    db.add(appt)
    db.flush()

    if not _active_relationship(db, doctor.id, patient.id):
        db.add(
            DoctorPatientRelationship(
                doctor_id=doctor.id,
                patient_id=patient.id,
                hospital_id=doctor.hospital_id,
                relationship_type="primary_care",
                can_view_records=True,
                can_create_records=True,
            )
        )

    req.status = "accepted"
    req.responded_at = datetime.now(timezone.utc)
    req.first_appointment_id = appt.id
    req.visit_location = payload.visit_location.strip()
    req.visit_instructions = (payload.visit_instructions or "").strip() or None

    _notify(
        db,
        patient.user_id,
        "care_request",
        "Your doctor accepted your request",
        "Your first visit is booked in person. Open Appointments to see the time and place.",
        "/patient/appointments",
    )
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="care_request",
        resource_type="care_request",
        resource_id=req.id,
        action="accept_care_request",
        outcome="success",
        ip_address=get_client_ip(request),
        metadata={"first_appointment_id": str(appt.id)},
    )
    db.commit()
    db.refresh(req)
    return _serialize_request(db, req, for_doctor=True)


@router.post("/care-requests/{request_id}/decline")
def decline_care_request(
    request_id: uuid.UUID,
    payload: CareRequestDecline,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _get_doctor_request(db, doctor, request_id)
    patient = db.get(Patient, req.patient_id)
    req.status = "declined"
    req.responded_at = datetime.now(timezone.utc)
    req.doctor_response = (payload.reason or "").strip() or None
    if patient:
        _notify(
            db,
            patient.user_id,
            "care_request",
            "Your doctor request was declined",
            "The doctor could not take your request. You can choose another doctor.",
            "/patient/find-doctor",
        )
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=req.patient_id,
        event_type="care_request",
        resource_type="care_request",
        resource_id=req.id,
        action="decline_care_request",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(req)
    return _serialize_request(db, req, for_doctor=True)


# ---------------------------------------------------------------------
# Patient header for the prescription pad
# ---------------------------------------------------------------------


def _intake_request(db: Session, patient_id: uuid.UUID, doctor_id: uuid.UUID | None) -> CareRequest | None:
    q = db.query(CareRequest).filter(CareRequest.patient_id == patient_id, CareRequest.status == "accepted")
    if doctor_id:
        mine = q.filter(CareRequest.doctor_id == doctor_id).order_by(desc(CareRequest.created_at)).first()
        if mine:
            return mine
    return q.order_by(desc(CareRequest.created_at)).first()


@router.get("/patients/{patient_id}/intake")
def patient_intake(
    patient_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Who the patient is and what brought them in: name, sex, age, allergies and preliminary symptoms."""
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    pat_user = db.get(User, patient.user_id)
    doctor = db.query(Doctor).filter(Doctor.user_id == user.id).first() if user.role == UserRole.DOCTOR.value else None
    req = _intake_request(db, patient.id, doctor.id if doctor else None)
    since = datetime.now(timezone.utc) - timedelta(days=14)
    recent = (
        db.query(SymptomLog)
        .filter(SymptomLog.patient_id == patient.id, SymptomLog.created_at >= since)
        .order_by(desc(SymptomLog.created_at))
        .limit(5)
        .all()
    )
    allergies = db.query(Allergy).filter(Allergy.patient_id == patient.id, Allergy.is_active.is_(True)).all()
    first_appt = db.get(Appointment, req.first_appointment_id) if req and req.first_appointment_id else None
    return {
        "patient_id": str(patient.id),
        "full_name": pat_user.full_name if pat_user else "Unknown",
        "medical_record_number": patient.medical_record_number,
        "biological_sex": patient.biological_sex,
        "age": _age(patient.date_of_birth),
        "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
        "blood_group": patient.blood_group,
        "allergies": [f"{a.allergen} ({a.reaction})" for a in allergies],
        "consultation_need": req.consultation_need if req else None,
        "preliminary_symptoms": req.preliminary_symptoms if req else None,
        "observed_symptoms": req.observed_symptoms if req else None,
        "first_visit": {**_appointment_brief(first_appt), "location": req.visit_location} if first_appt else None,
        "recent_symptoms": [
            {"symptom": s.symptom, "severity": s.severity, "triage_level": s.triage_level, "date": _aware(s.created_at).isoformat()}
            for s in recent
        ],
    }


@router.put("/patients/{patient_id}/intake")
def update_patient_intake(
    patient_id: uuid.UUID,
    payload: IntakeUpdate,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Doctor records the preliminary symptoms they observed (shown on the prescription pad)."""
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=True)
    req = _intake_request(db, patient.id, doctor.id)
    if req is None or req.doctor_id != doctor.id:
        # Patient came in through consent or an older appointment: keep an accepted record for this doctor
        req = CareRequest(
            patient_id=patient.id,
            doctor_id=doctor.id,
            consultation_need="Recorded by the doctor",
            status="accepted",
            responded_at=datetime.now(timezone.utc),
        )
        db.add(req)
    req.observed_symptoms = payload.observed_symptoms.strip() or None
    db.commit()
    return {"patient_id": str(patient.id), "observed_symptoms": req.observed_symptoms}
