from datetime import date, datetime, time, timedelta, timezone
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import and_, desc, or_
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.audit import AuditLog
from app.models.care_and_ai import EducationArticle, HealthReminder, Message, Notification
from app.models.clinical import Appointment
from app.models.enums import (
    AppointmentStatus,
    ConsentStatus,
    RelationshipStatus,
    UserRole,
    VerificationStatus,
)
from app.models.organization import (
    Department,
    Doctor,
    DoctorVerificationRequest,
    Hospital,
    HospitalAdmission,
    Patient,
)
from app.models.relationship import ConsentRecord, DoctorPatientRelationship
from app.models.user import User
from app.schemas.auth import DoctorVerificationReview
from app.schemas.care import (
    AdmissionCreate,
    AppointmentCreate,
    AppointmentUpdate,
    ConsentCreate,
    DepartmentCreate,
    DischargeRequest,
    DoctorAvailabilityUpdate,
    MessageCreate,
    ReminderCreate,
)
from app.security.permissions import (
    assert_patient_access,
    get_client_ip,
    get_current_user,
    get_hospital_for_admin,
    require_roles,
    require_verified_doctor,
)
from app.services.audit import log_audit_event
from app.services.meetings import is_valid_meet_link, provision_meeting

router = APIRouter(tags=["Care Coordination, Appointments, Messaging & Portals"])


def _create_notification(
    db: Session,
    *,
    user_id: uuid.UUID,
    category: str,
    title: str,
    preview: str,
    action_url: str | None = None,
) -> None:
    """Creates a privacy-safe notification without sensitive clinical details."""
    db.add(
        Notification(
            user_id=user_id,
            category=category,
            title=title,
            message_preview=preview,
            action_url=action_url,
        )
    )


# ---------------- DOCTOR PORTAL & PUBLIC DIRECTORY ----------------


@router.get("/doctors/verified")
def list_verified_doctors(
    specialisation: str | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = (
        db.query(Doctor, User)
        .join(User, Doctor.user_id == User.id)
        .filter(Doctor.verification_status == VerificationStatus.APPROVED.value)
    )
    if specialisation:
        q = q.filter(Doctor.specialisation.ilike(f"%{specialisation}%"))
    rows = q.all()
    results = []
    for doc, usr in rows:
        hosp = db.get(Hospital, doc.hospital_id) if doc.hospital_id else None
        results.append({
            "id": str(doc.id),
            "user_id": str(usr.id),
            "full_name": usr.full_name,
            "specialisation": doc.specialisation,
            "qualifications": doc.qualifications,
            "years_of_experience": doc.years_of_experience,
            "hospital_name": hosp.name if hosp else "Independent Practice",
            "teleconsultation_enabled": doc.teleconsultation_enabled,
            "availability_schedule": doc.availability_schedule or {},
        })
    return results


@router.get("/doctors/me/patients")
def list_my_assigned_patients(
    search: str | None = None,
    doctor: Doctor = Depends(require_verified_doctor),
    db: Session = Depends(get_db),
):
    """Returns ONLY patients within the verified doctor's active authorised scope."""
    now = datetime.now(timezone.utc)
    rel_patient_ids = {
        r.patient_id
        for r in db.query(DoctorPatientRelationship)
        .filter(
            DoctorPatientRelationship.doctor_id == doctor.id,
            DoctorPatientRelationship.status == RelationshipStatus.ACTIVE.value,
            or_(DoctorPatientRelationship.expires_at.is_(None), DoctorPatientRelationship.expires_at > now),
        )
        .all()
    }
    consent_patient_ids = {
        c.patient_id
        for c in db.query(ConsentRecord)
        .filter(
            ConsentRecord.granted_to_doctor_id == doctor.id,
            ConsentRecord.status == ConsentStatus.GRANTED.value,
            or_(ConsentRecord.expires_at.is_(None), ConsentRecord.expires_at > now),
        )
        .all()
    }
    allowed_ids = rel_patient_ids | consent_patient_ids
    if not allowed_ids:
        return []

    q = db.query(Patient, User).join(User, Patient.user_id == User.id).filter(Patient.id.in_(allowed_ids))
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(or_(User.full_name.ilike(term), Patient.medical_record_number.ilike(term)))

    return [
        {
            "id": str(p.id),
            "user_id": str(u.id),
            "full_name": u.full_name,
            "medical_record_number": p.medical_record_number,
            "date_of_birth": p.date_of_birth.isoformat() if p.date_of_birth else None,
            "biological_sex": p.biological_sex,
            "blood_group": p.blood_group,
            "district": p.district,
            "is_demo": p.is_demo,
        }
        for p, u in q.all()
    ]


# Working hours, the day schedule and the calendar live in app/api/scheduling.py


# ---------------- APPOINTMENTS ----------------


@router.get("/appointments")
def list_appointments(
    status_filter: str | None = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(Appointment)
    if user.role == UserRole.PATIENT.value:
        patient = db.query(Patient).filter(Patient.user_id == user.id).first()
        if not patient:
            return []
        q = q.filter(Appointment.patient_id == patient.id)
    elif user.role == UserRole.DOCTOR.value:
        doctor = require_verified_doctor(None, user=user, db=db)  # type: ignore[arg-type]
        q = q.filter(Appointment.doctor_id == doctor.id)
    elif user.role == UserRole.HOSPITAL_ADMIN.value:
        hosp = db.query(Hospital).filter(Hospital.admin_user_id == user.id).first()
        if not hosp:
            return []
        q = q.filter(Appointment.hospital_id == hosp.id)
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Role cannot list patient appointments.")

    if status_filter:
        q = q.filter(Appointment.status == status_filter)
    appts = q.order_by(desc(Appointment.scheduled_start)).all()

    results = []
    for a in appts:
        pat = db.get(Patient, a.patient_id)
        pat_user = db.get(User, pat.user_id) if pat else None
        doc = db.get(Doctor, a.doctor_id)
        doc_user = db.get(User, doc.user_id) if doc else None
        results.append({
            "id": str(a.id),
            "patient_id": str(a.patient_id),
            "patient_name": pat_user.full_name if pat_user else "Unknown",
            "doctor_id": str(a.doctor_id),
            "doctor_name": doc_user.full_name if doc_user else "Unknown",
            "doctor_specialisation": doc.specialisation if doc else None,
            "scheduled_start": a.scheduled_start.isoformat(),
            "scheduled_end": a.scheduled_end.isoformat(),
            "appointment_type": a.appointment_type,
            "reason": a.reason,
            "status": a.status,
            "is_follow_up": a.is_follow_up,
            "teleconsultation_link": a.teleconsultation_link,
            "meeting_provider": a.meeting_provider,
            "meeting_link_pending": a.appointment_type == "teleconsultation" and not a.teleconsultation_link,
            "priority": a.priority,
            "cancellation_reason": a.cancellation_reason,
            "is_demo": a.is_demo,
        })
    return results


@router.post("/appointments", status_code=status.HTTP_201_CREATED)
def book_appointment(
    payload: AppointmentCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doctor = db.get(Doctor, payload.doctor_id)
    if not doctor or doctor.verification_status != VerificationStatus.APPROVED.value:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Selected doctor is not verified.")

    if user.role == UserRole.PATIENT.value:
        patient = db.query(Patient).filter(Patient.user_id == user.id).first()
        if not patient:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found.")
        # Patients ask for a time and the doctor accepts or declines it (POST /appointment-requests)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Pick a free slot in your doctor's schedule and send a request; your doctor confirms it.",
        )
    elif user.role == UserRole.DOCTOR.value:
        caller_doc = require_verified_doctor(request, user=user, db=db)
        if not payload.patient_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="patient_id is required.")
        patient = assert_patient_access(db, user=user, patient_id=payload.patient_id, request=request, require_write=False)
        doctor = caller_doc
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only patients or verified doctors can book appointments.")

    if payload.scheduled_end <= payload.scheduled_start:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Appointment end time must be after start time.")

    if user.role == UserRole.PATIENT.value:
        start_utc = payload.scheduled_start if payload.scheduled_start.tzinfo else payload.scheduled_start.replace(tzinfo=timezone.utc)
        end_utc = payload.scheduled_end if payload.scheduled_end.tzinfo else payload.scheduled_end.replace(tzinfo=timezone.utc)
        conflict = (
            db.query(Appointment)
            .filter(
                Appointment.doctor_id == doctor.id,
                Appointment.status == AppointmentStatus.SCHEDULED.value,
                Appointment.scheduled_start < end_utc,
                Appointment.scheduled_end > start_utc,
            )
            .first()
        )
        if conflict:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This time slot is already booked. Please choose another available time.",
            )

    tele_link, meeting_provider = None, None
    if payload.appointment_type == "teleconsultation":
        # Google Meet is created automatically when configured; otherwise the doctor attaches a Meet link later
        meeting = provision_meeting(payload.scheduled_start, payload.scheduled_end)
        tele_link, meeting_provider = meeting.link, meeting.provider

    appt = Appointment(
        patient_id=patient.id,
        doctor_id=doctor.id,
        hospital_id=doctor.hospital_id,
        scheduled_start=payload.scheduled_start,
        scheduled_end=payload.scheduled_end,
        appointment_type=payload.appointment_type,
        reason=payload.reason,
        is_follow_up=payload.is_follow_up,
        priority=payload.priority,
        teleconsultation_link=tele_link,
        meeting_provider=meeting_provider,
        is_demo=patient.is_demo,
    )
    db.add(appt)
    db.flush()

    # Ensure active care relationship when patient books an appointment with a verified doctor
    existing_rel = (
        db.query(DoctorPatientRelationship)
        .filter(
            DoctorPatientRelationship.doctor_id == doctor.id,
            DoctorPatientRelationship.patient_id == patient.id,
            DoctorPatientRelationship.status == RelationshipStatus.ACTIVE.value,
        )
        .first()
    )
    if not existing_rel:
        db.add(
            DoctorPatientRelationship(
                doctor_id=doctor.id,
                patient_id=patient.id,
                hospital_id=doctor.hospital_id,
                relationship_type="appointment_care",
                can_view_records=True,
                can_create_records=True,
            )
        )

    # Privacy-safe notifications (no clinical reason exposed)
    _create_notification(
        db,
        user_id=doctor.user_id,
        category="appointment",
        title="New appointment scheduled",
        preview="You have a new scheduled appointment in your calendar.",
        action_url="/doctor/appointments",
    )
    _create_notification(
        db,
        user_id=patient.user_id,
        category="appointment",
        title="Appointment confirmed",
        preview="Your upcoming appointment has been scheduled. Sign in to view details.",
        action_url="/patient/appointments",
    )

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="appointment_book",
        resource_type="appointment",
        resource_id=appt.id,
        action="book_appointment",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"id": str(appt.id), "status": appt.status, "teleconsultation_link": appt.teleconsultation_link}


@router.patch("/appointments/{appointment_id}")
def update_appointment(
    appointment_id: uuid.UUID,
    payload: AppointmentUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    appt = db.get(Appointment, appointment_id)
    if not appt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found.")

    patient = db.get(Patient, appt.patient_id)
    doctor = db.get(Doctor, appt.doctor_id)
    if not ((patient and patient.user_id == user.id) or (doctor and doctor.user_id == user.id)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorised to modify this appointment.")

    is_doctor = bool(doctor and doctor.user_id == user.id)
    if not is_doctor:
        # Patients can cancel; a new time goes through a request the doctor accepts (POST /appointment-requests)
        if payload.scheduled_start or payload.scheduled_end or (payload.status and payload.status != "cancelled") or payload.teleconsultation_link is not None:
            if payload.teleconsultation_link is not None:
                raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the consulting doctor can set the meeting link.")
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Ask your doctor for a new time from the Appointments page.")
    if (payload.scheduled_start or payload.scheduled_end) and appt.status == AppointmentStatus.SCHEDULED.value:
        new_start = payload.scheduled_start or appt.scheduled_start
        new_end = payload.scheduled_end or appt.scheduled_end
        def _utc(dt: datetime) -> datetime:
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        clash = (
            db.query(Appointment)
            .filter(
                Appointment.doctor_id == appt.doctor_id,
                Appointment.id != appt.id,
                Appointment.status == AppointmentStatus.SCHEDULED.value,
                Appointment.scheduled_start < _utc(new_end),
                Appointment.scheduled_end > _utc(new_start),
            )
            .first()
        )
        if clash:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Another visit is already booked at that time.")
    if payload.scheduled_start:
        appt.scheduled_start = payload.scheduled_start
    if payload.scheduled_end:
        appt.scheduled_end = payload.scheduled_end
    if payload.status:
        appt.status = payload.status
    if payload.cancellation_reason:
        appt.cancellation_reason = payload.cancellation_reason
    def _aware(dt: datetime) -> datetime:
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

    if _aware(appt.scheduled_end) <= _aware(appt.scheduled_start):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Appointment end time must be after start time.")

    if payload.teleconsultation_link is not None:
        if not (doctor and doctor.user_id == user.id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the consulting doctor can set the meeting link.")
        if appt.appointment_type != "teleconsultation":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Meeting links apply to teleconsultations only.")
        if not is_valid_meet_link(payload.teleconsultation_link):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only Google Meet links of the form https://meet.google.com/abc-defg-hij are accepted.",
            )
        appt.teleconsultation_link = payload.teleconsultation_link.strip()
        appt.meeting_provider = "google_meet_manual"
        _create_notification(
            db,
            user_id=patient.user_id,
            category="appointment",
            title="Video consultation link ready",
            preview="Your doctor added a Google Meet link to your upcoming teleconsultation.",
            action_url="/patient/appointments",
        )

    db.commit()
    return {"id": str(appt.id), "status": appt.status, "teleconsultation_link": appt.teleconsultation_link}


# ---------------- CONSENT & PATIENT ACCESS LOG ----------------


@router.get("/consent/me")
def list_my_consents(user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    patient = db.query(Patient).filter(Patient.user_id == user.id).first()
    if not patient:
        return []
    consents = db.query(ConsentRecord).filter(ConsentRecord.patient_id == patient.id).order_by(desc(ConsentRecord.granted_at)).all()
    results = []
    for c in consents:
        doc_name = None
        hosp_name = None
        if c.granted_to_doctor_id:
            d = db.get(Doctor, c.granted_to_doctor_id)
            if d:
                du = db.get(User, d.user_id)
                doc_name = du.full_name if du else None
        if c.granted_to_hospital_id:
            h = db.get(Hospital, c.granted_to_hospital_id)
            hosp_name = h.name if h else None
        results.append({
            "id": str(c.id),
            "granted_to_doctor_id": str(c.granted_to_doctor_id) if c.granted_to_doctor_id else None,
            "doctor_name": doc_name,
            "granted_to_hospital_id": str(c.granted_to_hospital_id) if c.granted_to_hospital_id else None,
            "hospital_name": hosp_name,
            "scope": c.scope,
            "purpose": c.purpose,
            "status": c.status,
            "granted_at": c.granted_at.isoformat(),
            "expires_at": c.expires_at.isoformat() if c.expires_at else None,
            "revoked_at": c.revoked_at.isoformat() if c.revoked_at else None,
        })
    return results


@router.post("/consent", status_code=status.HTTP_201_CREATED)
def grant_consent(
    payload: ConsentCreate,
    request: Request,
    user: User = Depends(require_roles(UserRole.PATIENT)),
    db: Session = Depends(get_db),
):
    if not payload.granted_to_doctor_id and not payload.granted_to_hospital_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Specify a doctor or hospital to grant consent.")
    patient = db.query(Patient).filter(Patient.user_id == user.id).first()
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found.")

    consent = ConsentRecord(
        patient_id=patient.id,
        granted_to_doctor_id=payload.granted_to_doctor_id,
        granted_to_hospital_id=payload.granted_to_hospital_id,
        scope=payload.scope,
        purpose=payload.purpose,
        status=ConsentStatus.GRANTED.value,
        expires_at=payload.expires_at,
    )
    db.add(consent)
    db.flush()

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="consent_grant",
        resource_type="consent_record",
        resource_id=consent.id,
        action="grant_consent",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"id": str(consent.id), "status": consent.status}


@router.post("/consent/{consent_id}/revoke")
def revoke_consent(
    consent_id: uuid.UUID,
    request: Request,
    user: User = Depends(require_roles(UserRole.PATIENT)),
    db: Session = Depends(get_db),
):
    patient = db.query(Patient).filter(Patient.user_id == user.id).first()
    consent = db.get(ConsentRecord, consent_id)
    if not patient or not consent or consent.patient_id != patient.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consent record not found.")

    consent.status = ConsentStatus.REVOKED.value
    consent.revoked_at = datetime.now(timezone.utc)

    # Also revoke any matching appointment/care relationships if doctor-scoped
    if consent.granted_to_doctor_id:
        db.query(DoctorPatientRelationship).filter(
            DoctorPatientRelationship.patient_id == patient.id,
            DoctorPatientRelationship.doctor_id == consent.granted_to_doctor_id,
            DoctorPatientRelationship.status == RelationshipStatus.ACTIVE.value,
        ).update({"status": RelationshipStatus.REVOKED.value, "revoked_at": datetime.now(timezone.utc)})

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="consent_revoke",
        resource_type="consent_record",
        resource_id=consent.id,
        action="revoke_consent",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"id": str(consent.id), "status": consent.status}


@router.get("/patients/{patient_id}/audit-log")
def get_patient_access_audit_log(
    patient_id: uuid.UUID,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.patient_id == patient.id)
        .order_by(desc(AuditLog.created_at))
        .limit(100)
        .all()
    )
    actor_ids = {l.actor_user_id for l in logs if l.actor_user_id}
    actor_names = {u.id: u.full_name for u in db.query(User).filter(User.id.in_(actor_ids)).all()} if actor_ids else {}

    return [
        {
            "id": str(l.id),
            "actor_name": actor_names.get(l.actor_user_id, "System") if l.actor_user_id else "System",
            "actor_role": l.actor_role,
            "event_type": l.event_type,
            "resource_type": l.resource_type,
            "action": l.action,
            "outcome": l.outcome,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]


# ---------------- MESSAGING & NOTIFICATIONS & REMINDERS ----------------


@router.get("/messages")
def list_messages(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    msgs = (
        db.query(Message)
        .filter(or_(Message.sender_user_id == user.id, Message.recipient_user_id == user.id))
        .order_by(desc(Message.created_at))
        .limit(100)
        .all()
    )
    uid_set = {m.sender_user_id for m in msgs} | {m.recipient_user_id for m in msgs}
    users_map = {u.id: u.full_name for u in db.query(User).filter(User.id.in_(uid_set)).all()} if uid_set else {}
    return [
        {
            "id": str(m.id),
            "sender_user_id": str(m.sender_user_id),
            "sender_name": users_map.get(m.sender_user_id, "Unknown"),
            "recipient_user_id": str(m.recipient_user_id),
            "recipient_name": users_map.get(m.recipient_user_id, "Unknown"),
            "patient_id": str(m.patient_id),
            "subject": m.subject,
            "body": m.body,
            "is_read": m.is_read,
            "created_at": m.created_at.isoformat(),
        }
        for m in msgs
    ]


@router.post("/messages", status_code=status.HTTP_201_CREATED)
def send_secure_message(
    payload: MessageCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recipient = db.get(User, payload.recipient_user_id)
    if not recipient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipient not found.")

    if user.role == UserRole.PATIENT.value:
        patient = db.query(Patient).filter(Patient.user_id == user.id).first()
        if not patient:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found.")
        doc = db.query(Doctor).filter(Doctor.user_id == recipient.id, Doctor.verification_status == "approved").first()
        if not doc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Patients may only message verified doctors.")
    elif user.role == UserRole.DOCTOR.value:
        require_verified_doctor(request, user=user, db=db)
        if not payload.patient_id:
            target_pat = db.query(Patient).filter(Patient.user_id == recipient.id).first()
            if not target_pat:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="patient_id required.")
            patient = assert_patient_access(db, user=user, patient_id=target_pat.id, request=request, require_write=False)
        else:
            patient = assert_patient_access(db, user=user, patient_id=payload.patient_id, request=request, require_write=False)
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Role cannot use clinical messaging.")

    msg = Message(
        sender_user_id=user.id,
        recipient_user_id=recipient.id,
        patient_id=patient.id,
        subject=payload.subject.strip(),
        body=payload.body.strip(),
        is_demo=patient.is_demo,
    )
    db.add(msg)
    _create_notification(
        db,
        user_id=recipient.id,
        category="message",
        title="New secure message",
        preview="You received a new encrypted message. Open your portal to read it.",
        action_url=f"/{recipient.role}/messages" if recipient.role in ("patient", "doctor") else None,
    )
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="secure_message",
        resource_type="message",
        resource_id=msg.id,
        action="send_message",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"id": str(msg.id), "created_at": msg.created_at.isoformat()}


@router.get("/notifications")
def list_notifications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    items = (
        db.query(Notification)
        .filter(Notification.user_id == user.id)
        .order_by(desc(Notification.created_at))
        .limit(50)
        .all()
    )
    return [
        {
            "id": str(n.id),
            "category": n.category,
            "title": n.title,
            "message_preview": n.message_preview,
            "action_url": n.action_url,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in items
    ]


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: uuid.UUID, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    n.is_read = True
    db.commit()
    return {"id": str(n.id), "is_read": True}


@router.get("/reminders")
def list_reminders(
    patient_id: uuid.UUID | None = None,
    request: Request = None,  # type: ignore[assignment]
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role == UserRole.PATIENT.value:
        pat = db.query(Patient).filter(Patient.user_id == user.id).first()
        if not pat:
            return []
        target_id = pat.id
    elif patient_id:
        pat = assert_patient_access(db, user=user, patient_id=patient_id, request=request, require_write=False)
        target_id = pat.id
    else:
        return []

    rems = (
        db.query(HealthReminder)
        .filter(HealthReminder.patient_id == target_id)
        .order_by(HealthReminder.scheduled_for)
        .all()
    )
    return [
        {
            "id": str(r.id),
            "reminder_type": r.reminder_type,
            "title": r.title,
            "instructions": r.instructions,
            "scheduled_for": r.scheduled_for.isoformat(),
            "recurrence": r.recurrence,
            "is_completed": r.is_completed,
        }
        for r in rems
    ]


@router.post("/reminders", status_code=status.HTTP_201_CREATED)
def create_reminder(
    payload: ReminderCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user.role == UserRole.PATIENT.value:
        patient = db.query(Patient).filter(Patient.user_id == user.id).first()
        if not patient:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found.")
    elif user.role == UserRole.DOCTOR.value:
        require_verified_doctor(request, user=user, db=db)
        if not payload.patient_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="patient_id required.")
        patient = assert_patient_access(db, user=user, patient_id=payload.patient_id, request=request, require_write=True)
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not permitted to schedule reminders.")

    rem = HealthReminder(
        patient_id=patient.id,
        reminder_type=payload.reminder_type,
        title=payload.title,
        instructions=payload.instructions,
        scheduled_for=payload.scheduled_for,
        recurrence=payload.recurrence,
        is_demo=patient.is_demo,
    )
    db.add(rem)
    db.commit()
    return {"id": str(rem.id), "title": rem.title}


@router.post("/reminders/{reminder_id}/complete")
def complete_reminder(
    reminder_id: uuid.UUID,
    user: User = Depends(require_roles(UserRole.PATIENT)),
    db: Session = Depends(get_db),
):
    patient = db.query(Patient).filter(Patient.user_id == user.id).first()
    rem = db.get(HealthReminder, reminder_id)
    if not patient or not rem or rem.patient_id != patient.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    rem.is_completed = True
    rem.completed_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": str(rem.id), "is_completed": True}


# ---------------- HOSPITAL PORTAL ----------------


@router.get("/hospital/overview")
def hospital_overview(
    hospital: Hospital = Depends(get_hospital_for_admin),
    db: Session = Depends(get_db),
):
    departments = db.query(Department).filter(Department.hospital_id == hospital.id).all()
    doctors = db.query(Doctor).filter(Doctor.hospital_id == hospital.id).all()
    admissions = db.query(HospitalAdmission).filter(HospitalAdmission.hospital_id == hospital.id).all()
    appointments = db.query(Appointment).filter(Appointment.hospital_id == hospital.id).all()

    return {
        "hospital": {
            "id": str(hospital.id),
            "name": hospital.name,
            "registration_number": hospital.registration_number,
            "hospital_type": hospital.hospital_type,
            "city": hospital.city,
            "state": hospital.state,
            "verification_status": hospital.verification_status,
            "is_rural_clinic": hospital.is_rural_clinic,
        },
        "metrics": {
            "departments_count": len(departments),
            "doctors_count": len(doctors),
            "active_admissions": sum(1 for a in admissions if a.status == "admitted"),
            "total_appointments": len(appointments),
        },
        "access_policy_notice": "Hospital access is restricted to patients with an active admission or explicit hospital consent.",
    }


@router.get("/hospital/departments")
def list_departments(hospital: Hospital = Depends(get_hospital_for_admin), db: Session = Depends(get_db)):
    depts = db.query(Department).filter(Department.hospital_id == hospital.id).all()
    return [{"id": str(d.id), "name": d.name, "description": d.description, "head_doctor_name": d.head_doctor_name} for d in depts]


@router.post("/hospital/departments", status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    hospital: Hospital = Depends(get_hospital_for_admin),
    db: Session = Depends(get_db),
):
    dept = Department(hospital_id=hospital.id, **payload.model_dump())
    db.add(dept)
    db.commit()
    return {"id": str(dept.id), "name": dept.name}


@router.get("/hospital/doctors")
def list_hospital_doctors(hospital: Hospital = Depends(get_hospital_for_admin), db: Session = Depends(get_db)):
    rows = db.query(Doctor, User).join(User, Doctor.user_id == User.id).filter(Doctor.hospital_id == hospital.id).all()
    return [
        {
            "id": str(d.id),
            "full_name": u.full_name,
            "email": u.email,
            "specialisation": d.specialisation,
            "medical_license_number": d.medical_license_number,
            "verification_status": d.verification_status,
        }
        for d, u in rows
    ]


@router.post("/hospital/doctors/{doctor_id}/verify")
def hospital_verify_doctor(
    doctor_id: uuid.UUID,
    payload: DoctorVerificationReview,
    request: Request,
    hospital: Hospital = Depends(get_hospital_for_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.get(Doctor, doctor_id)
    if not doc or doc.hospital_id != hospital.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor does not belong to this hospital.")
    doc.verification_status = payload.decision
    req = db.query(DoctorVerificationRequest).filter(DoctorVerificationRequest.doctor_id == doc.id).first()
    if req:
        req.status = payload.decision
        req.reviewed_by_user_id = user.id
        req.review_notes = payload.review_notes
        req.reviewed_at = datetime.now(timezone.utc)
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        event_type="hospital_doctor_verification",
        resource_type="doctor",
        resource_id=doc.id,
        action=f"institutional_verify_{payload.decision}",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"doctor_id": str(doc.id), "verification_status": doc.verification_status}


@router.get("/hospital/admissions")
def list_hospital_admissions(hospital: Hospital = Depends(get_hospital_for_admin), db: Session = Depends(get_db)):
    adms = (
        db.query(HospitalAdmission)
        .filter(HospitalAdmission.hospital_id == hospital.id)
        .order_by(desc(HospitalAdmission.admitted_at))
        .all()
    )
    results = []
    for a in adms:
        p = db.get(Patient, a.patient_id)
        pu = db.get(User, p.user_id) if p else None
        results.append({
            "id": str(a.id),
            "patient_id": str(a.patient_id),
            "patient_name": pu.full_name if pu else "Unknown",
            "mrn": p.medical_record_number if p else None,
            "ward_bed": a.ward_bed,
            "admission_reason": a.admission_reason,
            "status": a.status,
            "admitted_at": a.admitted_at.isoformat(),
            "discharged_at": a.discharged_at.isoformat() if a.discharged_at else None,
            "discharge_summary": a.discharge_summary,
        })
    return results


@router.post("/hospital/admissions", status_code=status.HTTP_201_CREATED)
def admit_patient(
    payload: AdmissionCreate,
    request: Request,
    hospital: Hospital = Depends(get_hospital_for_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    patient = db.get(Patient, payload.patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient not found.")

    # Require existing hospital consent OR attending doctor care relationship before admitting
    now = datetime.now(timezone.utc)
    has_consent = (
        db.query(ConsentRecord)
        .filter(
            ConsentRecord.patient_id == patient.id,
            ConsentRecord.granted_to_hospital_id == hospital.id,
            ConsentRecord.status == ConsentStatus.GRANTED.value,
            or_(ConsentRecord.expires_at.is_(None), ConsentRecord.expires_at > now),
        )
        .first()
    )
    if not has_consent:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Patient hospital admission consent is required before initiating an admission.",
        )

    adm = HospitalAdmission(
        hospital_id=hospital.id,
        department_id=payload.department_id,
        patient_id=patient.id,
        attending_doctor_id=payload.attending_doctor_id,
        ward_bed=payload.ward_bed,
        admission_reason=payload.admission_reason,
        status="admitted",
        is_demo=patient.is_demo,
    )
    db.add(adm)
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="hospital_admission",
        resource_type="hospital_admission",
        action="admit_patient",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"id": str(adm.id), "status": adm.status}


@router.post("/hospital/admissions/{admission_id}/discharge")
def discharge_patient(
    admission_id: uuid.UUID,
    payload: DischargeRequest,
    request: Request,
    hospital: Hospital = Depends(get_hospital_for_admin),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    adm = db.get(HospitalAdmission, admission_id)
    if not adm or adm.hospital_id != hospital.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admission record not found.")
    adm.status = "discharged"
    adm.discharged_at = datetime.now(timezone.utc)
    adm.discharge_summary = payload.discharge_summary
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=adm.patient_id,
        event_type="hospital_discharge",
        resource_type="hospital_admission",
        resource_id=adm.id,
        action="discharge_patient",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"id": str(adm.id), "status": adm.status}


@router.get("/education/articles")
def list_education_articles(
    category: str | None = None,
    db: Session = Depends(get_db),
):
    q = db.query(EducationArticle).filter(EducationArticle.is_published.is_(True))
    if category:
        q = q.filter(EducationArticle.category == category)
    articles = q.order_by(desc(EducationArticle.created_at)).all()
    return [
        {
            "id": str(a.id),
            "slug": a.slug,
            "category": a.category,
            "title_en": a.title_en,
            "title_ta": a.title_ta,
            "summary_en": a.summary_en,
            "summary_ta": a.summary_ta,
            "content_en": a.content_en,
            "content_ta": a.content_ta,
            "source_citation": a.source_citation,
        }
        for a in articles
    ]

