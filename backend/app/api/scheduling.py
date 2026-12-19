"""Doctor working hours in 30-minute slots, the day schedule patients see, and appointment requests.

* The doctor marks working hours as 30-minute slots per weekday (stored as merged "HH:MM-HH:MM" ranges).
* Patients see the doctor's day: free, booked, requested, break and past slots (no other patients' details).
* A patient asks for a follow-up at a free slot, or asks to move a visit the doctor scheduled to a free slot.
  The doctor accepts (the visit is created or moved) or declines (a scheduled visit stays as it was).
"""
from datetime import date, datetime, time, timedelta, timezone
import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.care_and_ai import Notification
from app.models.clinical import Appointment
from app.models.enums import AppointmentStatus, RelationshipStatus, UserRole, VerificationStatus
from app.models.features import AppointmentRequest
from app.models.organization import Doctor, Hospital, Patient
from app.models.relationship import DoctorPatientRelationship
from app.models.user import User
from app.schemas.care import DoctorAvailabilityUpdate
from app.schemas.features import AppointmentRequestCreate, AppointmentRequestDecline
from app.security.permissions import get_client_ip, get_current_user, require_roles, require_verified_doctor
from app.services.audit import log_audit_event
from app.services.meetings import provision_meeting

router = APIRouter(tags=["Scheduling"])

SLOT_MINUTES = 30
SLOT = timedelta(minutes=SLOT_MINUTES)
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
MAX_PENDING_FOLLOW_UPS = 3
_RANGE_RE = re.compile(r"^\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*$")


def _aware(dt: datetime) -> datetime:
    """SQLite returns naive datetimes; treat them as UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _minutes(raw: str) -> tuple[int, int] | None:
    m = _RANGE_RE.match(str(raw))
    if not m:
        return None
    h1, m1, h2, m2 = (int(g) for g in m.groups())
    start, end = h1 * 60 + m1, h2 * 60 + m2
    if h2 == 24 and m2 == 0:
        end = 24 * 60
    elif not (0 <= h2 <= 23 and 0 <= m2 <= 59):
        return None
    if not (0 <= h1 <= 23 and 0 <= m1 <= 59) or end <= start:
        return None
    return start, end


def _fmt(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def slot_starts(ranges: list | None) -> list[int]:
    """Every 30-minute slot (minutes after midnight) that lies fully inside the given ranges."""
    starts: set[int] = set()
    for raw in ranges or []:
        parsed = _minutes(raw)
        if not parsed:
            continue
        start, end = parsed
        # Align to the half hour so slots line up across days ("10:15-12:00" gives 10:30, 11:00, 11:30)
        cur = -(-start // SLOT_MINUTES) * SLOT_MINUTES
        while cur + SLOT_MINUTES <= end:
            starts.add(cur)
            cur += SLOT_MINUTES
    return sorted(starts)


def merge_slots(starts: list[int]) -> list[str]:
    out: list[str] = []
    run_start = prev = None
    for s in sorted(set(starts)):
        if run_start is None:
            run_start = prev = s
        elif s == prev + SLOT_MINUTES:
            prev = s
        else:
            out.append(f"{_fmt(run_start)}-{_fmt(prev + SLOT_MINUTES)}")
            run_start = prev = s
    if run_start is not None:
        out.append(f"{_fmt(run_start)}-{_fmt(prev + SLOT_MINUTES)}")
    return out


def normalise_schedule(raw: dict | None) -> dict[str, list[str]]:
    raw = raw or {}
    return {day: merge_slots(slot_starts(raw.get(day) if isinstance(raw.get(day), list) else [])) for day in WEEKDAYS}


def _notify(db: Session, user_id: uuid.UUID, title: str, preview: str, action_url: str) -> None:
    # Privacy-safe: no clinical details in notification text
    db.add(Notification(user_id=user_id, category="appointment", title=title, message_preview=preview, action_url=action_url))


def _local_tz(tz_offset_minutes: int) -> timezone:
    # JS getTimezoneOffset() = UTC - local in minutes (IST is -330)
    return timezone(timedelta(minutes=-tz_offset_minutes))


def _name(db: Session, user_id: uuid.UUID | None) -> str | None:
    u = db.get(User, user_id) if user_id else None
    return u.full_name if u else None


# ---------------------------------------------------------------------
# Day schedule
# ---------------------------------------------------------------------


def build_schedule(
    db: Session,
    doctor: Doctor,
    *,
    base_date: date,
    days: int,
    tz_offset_minutes: int,
    viewer_patient_id: uuid.UUID | None = None,
    doctor_view: bool = False,
) -> list[dict]:
    """The doctor's days as 30-minute slots, from the first to the last working slot of each day.

    Slot status: available | booked | requested | break | past. Patients also see which booked or requested
    slots are their own (`mine`); the doctor additionally sees the patient and the visit in each slot.
    """
    tz = _local_tz(tz_offset_minutes)
    now = datetime.now(timezone.utc)
    range_start = datetime.combine(base_date, time.min, tzinfo=tz).astimezone(timezone.utc)
    range_end = datetime.combine(base_date + timedelta(days=days), time.min, tzinfo=tz).astimezone(timezone.utc)

    appts = (
        db.query(Appointment)
        .filter(
            Appointment.doctor_id == doctor.id,
            Appointment.status == AppointmentStatus.SCHEDULED.value,
            Appointment.scheduled_end > range_start,
            Appointment.scheduled_start < range_end,
        )
        .all()
    )
    requests = (
        db.query(AppointmentRequest)
        .filter(
            AppointmentRequest.doctor_id == doctor.id,
            AppointmentRequest.status == "pending",
            AppointmentRequest.requested_end > range_start,
            AppointmentRequest.requested_start < range_end,
        )
        .all()
    )
    names: dict[uuid.UUID, str] = {}
    if doctor_view:
        pids = {a.patient_id for a in appts} | {r.patient_id for r in requests}
        if pids:
            rows = db.query(Patient.id, User.full_name).join(User, Patient.user_id == User.id).filter(Patient.id.in_(pids)).all()
            names = {pid: n for pid, n in rows}

    schedule = doctor.availability_schedule or {}
    out = []
    for offset in range(days):
        day = base_date + timedelta(days=offset)
        weekday = WEEKDAYS[day.weekday()]
        working = slot_starts(schedule.get(weekday) if isinstance(schedule, dict) else None)
        slots = []
        # Visits booked outside the working hours (e.g. a first visit fixed before the hours were set) still show
        day_start = datetime.combine(day, time.min, tzinfo=tz)
        booked_minutes = set()
        for a in appts:
            a_start = max(_aware(a.scheduled_start).astimezone(tz), day_start)
            a_end = min(_aware(a.scheduled_end).astimezone(tz), day_start + timedelta(days=1))
            if a_end <= a_start:
                continue
            m = int((a_start - day_start).total_seconds() // 60) // SLOT_MINUTES * SLOT_MINUTES
            while day_start + timedelta(minutes=m) < a_end and m < 24 * 60:
                booked_minutes.add(m)
                m += SLOT_MINUTES
        span = sorted(set(working) | booked_minutes)
        if span:
            working_set = set(working)
            for minute in range(span[0], span[-1] + SLOT_MINUTES, SLOT_MINUTES):
                local_start = datetime.combine(day, time.min, tzinfo=tz) + timedelta(minutes=minute)
                start = local_start.astimezone(timezone.utc)
                end = start + SLOT
                slot: dict = {
                    "start": start.isoformat(),
                    "end": end.isoformat(),
                    "time_label": f"{_fmt(minute)} - {_fmt(minute + SLOT_MINUTES)}",
                    "mine": False,
                }
                appt = next((a for a in appts if _aware(a.scheduled_start) < end and _aware(a.scheduled_end) > start), None)
                req = next((r for r in requests if _aware(r.requested_start) < end and _aware(r.requested_end) > start), None)
                if appt:
                    slot["status"] = "booked"
                elif minute not in working_set:
                    slot["status"] = "break"
                elif start <= now:
                    slot["status"] = "past"
                elif req:
                    slot["status"] = "requested"
                else:
                    slot["status"] = "available"
                if appt and viewer_patient_id and appt.patient_id == viewer_patient_id:
                    slot["mine"] = True
                    slot["appointment_id"] = str(appt.id)
                if slot["status"] == "requested" and viewer_patient_id and req.patient_id == viewer_patient_id:
                    slot["mine"] = True
                    slot["request_id"] = str(req.id)
                if doctor_view and appt:
                    slot.update({
                        "appointment_id": str(appt.id),
                        "patient_id": str(appt.patient_id),
                        "patient_name": names.get(appt.patient_id),
                        "appointment_type": appt.appointment_type,
                        "is_follow_up": appt.is_follow_up,
                        "reason": appt.reason,
                    })
                elif doctor_view and req and slot["status"] == "requested":
                    slot.update({"request_id": str(req.id), "patient_name": names.get(req.patient_id), "request_kind": req.kind})
                slot["is_available"] = slot["status"] == "available"
                slots.append(slot)
        out.append({
            "date": day.isoformat(),
            "weekday": weekday,
            "is_day_off": not working,
            "working_hours": merge_slots(working),
            "available_count": sum(1 for s in slots if s["status"] == "available"),
            "slots": slots,
        })
    return out


def _doctor_or_404(db: Session, doctor_id: uuid.UUID) -> Doctor:
    doctor = db.get(Doctor, doctor_id)
    if not doctor or doctor.verification_status != VerificationStatus.APPROVED.value:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Verified doctor not found.")
    return doctor


@router.get("/doctors/{doctor_id}/calendar")
def get_doctor_calendar(
    doctor_id: uuid.UUID,
    start_date: date | None = None,
    days: int = Query(default=14, ge=1, le=28),
    tz_offset_minutes: int = Query(default=0, ge=-840, le=840),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """A verified doctor's day schedule in 30-minute slots (other patients' details are never included)."""
    doctor = _doctor_or_404(db, doctor_id)
    viewer = db.query(Patient).filter(Patient.user_id == user.id).first() if user.role == UserRole.PATIENT.value else None
    base = start_date or (datetime.now(timezone.utc) - timedelta(minutes=tz_offset_minutes)).date()
    hosp = db.get(Hospital, doctor.hospital_id) if doctor.hospital_id else None
    schedule = doctor.availability_schedule or {}
    return {
        "doctor_id": str(doctor.id),
        "doctor_name": _name(db, doctor.user_id) or "Doctor",
        "specialisation": doctor.specialisation,
        "qualifications": doctor.qualifications,
        "years_of_experience": doctor.years_of_experience,
        "hospital_name": hosp.name if hosp else "Independent Practice",
        "teleconsultation_enabled": doctor.teleconsultation_enabled,
        "slot_minutes": SLOT_MINUTES,
        "has_schedule": any(slot_starts(v) for v in schedule.values() if isinstance(v, list)),
        "availability_schedule": schedule,
        "days": build_schedule(
            db, doctor, base_date=base, days=days, tz_offset_minutes=tz_offset_minutes, viewer_patient_id=viewer.id if viewer else None
        ),
    }


@router.get("/doctors/me/schedule")
def get_my_schedule(
    start_date: date | None = None,
    days: int = Query(default=7, ge=1, le=28),
    tz_offset_minutes: int = Query(default=0, ge=-840, le=840),
    doctor: Doctor = Depends(require_verified_doctor),
    db: Session = Depends(get_db),
):
    """The doctor's own day schedule, with the patient and visit in each booked or requested slot."""
    base = start_date or (datetime.now(timezone.utc) - timedelta(minutes=tz_offset_minutes)).date()
    schedule = doctor.availability_schedule or {}
    return {
        "doctor_id": str(doctor.id),
        "slot_minutes": SLOT_MINUTES,
        "has_schedule": any(slot_starts(v) for v in schedule.values() if isinstance(v, list)),
        "days": build_schedule(db, doctor, base_date=base, days=days, tz_offset_minutes=tz_offset_minutes, doctor_view=True),
    }


@router.get("/doctors/me/availability")
def get_my_availability(doctor: Doctor = Depends(require_verified_doctor)):
    return {
        "doctor_id": str(doctor.id),
        "slot_minutes": SLOT_MINUTES,
        "availability_schedule": normalise_schedule(doctor.availability_schedule),
        "teleconsultation_enabled": doctor.teleconsultation_enabled,
    }


@router.put("/doctors/me/availability")
def update_doctor_availability(
    payload: DoctorAvailabilityUpdate,
    doctor: Doctor = Depends(require_verified_doctor),
    db: Session = Depends(get_db),
):
    doctor.availability_schedule = normalise_schedule(payload.availability_schedule)
    doctor.teleconsultation_enabled = payload.teleconsultation_enabled
    db.commit()
    return {
        "doctor_id": str(doctor.id),
        "slot_minutes": SLOT_MINUTES,
        "availability_schedule": doctor.availability_schedule,
        "teleconsultation_enabled": doctor.teleconsultation_enabled,
    }


# ---------------------------------------------------------------------
# Appointment requests
# ---------------------------------------------------------------------


def _clash(db: Session, doctor_id: uuid.UUID, start: datetime, end: datetime, exclude_id: uuid.UUID | None = None) -> Appointment | None:
    q = db.query(Appointment).filter(
        Appointment.doctor_id == doctor_id,
        Appointment.status == AppointmentStatus.SCHEDULED.value,
        Appointment.scheduled_start < end,
        Appointment.scheduled_end > start,
    )
    if exclude_id:
        q = q.filter(Appointment.id != exclude_id)
    return q.first()


def _slots_free(db: Session, doctor: Doctor, start: datetime, end: datetime, tz_offset_minutes: int, exclude_appt: uuid.UUID | None) -> bool:
    """Every 30-minute slot from start to end is a free working slot of the doctor (the visit being moved excluded)."""
    local_day = (start - timedelta(minutes=tz_offset_minutes)).date()
    day = build_schedule(db, doctor, base_date=local_day, days=1, tz_offset_minutes=tz_offset_minutes)[0]
    by_start = {datetime.fromisoformat(s["start"]): s for s in day["slots"]}
    cur = start
    while cur < end:
        slot = by_start.get(cur)
        if not slot:
            return False
        if slot["status"] != "available":
            # The patient's own visit being moved may overlap its new time
            if not (exclude_appt and slot["status"] == "booked" and not _clash(db, doctor.id, cur, cur + SLOT, exclude_appt)):
                return False
        cur += SLOT
    return True


def _in_care(db: Session, doctor_id: uuid.UUID, patient_id: uuid.UUID) -> bool:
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
        is not None
    )


def _serialise(db: Session, r: AppointmentRequest) -> dict:
    appt = db.get(Appointment, r.appointment_id) if r.appointment_id else None
    pat = db.get(Patient, r.patient_id)
    doc = db.get(Doctor, r.doctor_id)
    return {
        "id": str(r.id),
        "kind": r.kind,
        "status": r.status,
        "patient_id": str(r.patient_id),
        "patient_name": _name(db, pat.user_id) if pat else None,
        "doctor_id": str(r.doctor_id),
        "doctor_name": _name(db, doc.user_id) if doc else None,
        "doctor_specialisation": doc.specialisation if doc else None,
        "requested_start": _aware(r.requested_start).isoformat(),
        "requested_end": _aware(r.requested_end).isoformat(),
        "appointment_type": r.appointment_type,
        "reason": r.reason,
        "doctor_response": r.doctor_response,
        "responded_at": _aware(r.responded_at).isoformat() if r.responded_at else None,
        "created_at": _aware(r.created_at).isoformat(),
        "appointment": {
            "id": str(appt.id),
            "scheduled_start": _aware(appt.scheduled_start).isoformat(),
            "scheduled_end": _aware(appt.scheduled_end).isoformat(),
            "appointment_type": appt.appointment_type,
            "status": appt.status,
            "reason": appt.reason,
        }
        if appt
        else None,
    }


@router.post("/appointment-requests", status_code=status.HTTP_201_CREATED)
def create_appointment_request(
    payload: AppointmentRequestCreate,
    request: Request,
    user: User = Depends(require_roles(UserRole.PATIENT)),
    db: Session = Depends(get_db),
):
    patient = db.query(Patient).filter(Patient.user_id == user.id).first()
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient profile not found.")
    start = _aware(payload.scheduled_start).astimezone(timezone.utc)
    if start <= datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Choose a time in the future.")

    appt = None
    if payload.kind == "reschedule":
        appt = db.get(Appointment, payload.appointment_id) if payload.appointment_id else None
        if not appt or appt.patient_id != patient.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Appointment not found.")
        if appt.status != AppointmentStatus.SCHEDULED.value or _aware(appt.scheduled_start) <= datetime.now(timezone.utc):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only upcoming scheduled visits can be moved.")
        if (
            db.query(AppointmentRequest)
            .filter(AppointmentRequest.appointment_id == appt.id, AppointmentRequest.kind == "reschedule", AppointmentRequest.status == "pending")
            .first()
        ):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You already asked to move this visit. Wait for the doctor's answer or cancel that request.")
        doctor = db.get(Doctor, appt.doctor_id)
        end = start + (_aware(appt.scheduled_end) - _aware(appt.scheduled_start))
        appointment_type = appt.appointment_type
    else:
        if not payload.doctor_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="doctor_id is required.")
        doctor = _doctor_or_404(db, payload.doctor_id)
        if not _in_care(db, doctor.id, patient.id):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Choose this doctor and wait for them to accept you first.")
        pending = (
            db.query(AppointmentRequest)
            .filter(AppointmentRequest.patient_id == patient.id, AppointmentRequest.kind == "follow_up", AppointmentRequest.status == "pending")
            .count()
        )
        if pending >= MAX_PENDING_FOLLOW_UPS:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You have several requests waiting. Wait for the doctor to answer them first.")
        end = start + SLOT
        appointment_type = payload.appointment_type
        if appointment_type == "teleconsultation" and not doctor.teleconsultation_enabled:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This doctor does not offer video consultations.")

    if not _slots_free(db, doctor, start, end, payload.tz_offset_minutes, appt.id if appt else None):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That time is not free in the doctor's schedule. Pick a free slot.")

    req = AppointmentRequest(
        patient_id=patient.id,
        doctor_id=doctor.id,
        kind=payload.kind,
        appointment_id=appt.id if appt else None,
        requested_start=start,
        requested_end=end,
        appointment_type=appointment_type,
        reason=(payload.reason or "").strip() or None,
    )
    db.add(req)
    db.flush()
    _notify(
        db,
        _doctor_user_id(doctor),
        "Patient asked to move a visit" if payload.kind == "reschedule" else "New follow-up request",
        "A patient asked for a new time. Open Appointments to accept or decline.",
        "/doctor/appointments",
    )
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="appointment_request_create",
        resource_type="appointment_request",
        resource_id=req.id,
        action=f"request_{payload.kind}",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return _serialise(db, req)


def _doctor_user_id(doctor: Doctor) -> uuid.UUID:
    return doctor.user_id


@router.get("/appointment-requests")
def list_appointment_requests(
    status_filter: str | None = Query(default=None, alias="status", pattern="^(pending|accepted|declined|cancelled)$"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(AppointmentRequest)
    if user.role == UserRole.PATIENT.value:
        patient = db.query(Patient).filter(Patient.user_id == user.id).first()
        if not patient:
            return []
        q = q.filter(AppointmentRequest.patient_id == patient.id)
    elif user.role == UserRole.DOCTOR.value:
        doctor = db.query(Doctor).filter(Doctor.user_id == user.id).first()
        if not doctor:
            return []
        q = q.filter(AppointmentRequest.doctor_id == doctor.id)
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not available for this role.")
    if status_filter:
        q = q.filter(AppointmentRequest.status == status_filter)
    return [_serialise(db, r) for r in q.order_by(desc(AppointmentRequest.created_at)).limit(100).all()]


def _doctor_request(db: Session, request_id: uuid.UUID, doctor: Doctor) -> AppointmentRequest:
    req = db.get(AppointmentRequest, request_id)
    if not req or req.doctor_id != doctor.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found.")
    if req.status != "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This request was already answered.")
    return req


@router.post("/appointment-requests/{request_id}/accept")
def accept_appointment_request(
    request_id: uuid.UUID,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _doctor_request(db, request_id, doctor)
    start, end = _aware(req.requested_start), _aware(req.requested_end)
    if start <= datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This time has already passed. Decline it so the patient can pick another.")
    if _clash(db, doctor.id, start, end, req.appointment_id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="You already have a visit at that time. Decline this request instead.")
    patient = db.get(Patient, req.patient_id)

    if req.kind == "reschedule":
        appt = db.get(Appointment, req.appointment_id) if req.appointment_id else None
        if not appt or appt.status != AppointmentStatus.SCHEDULED.value:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That visit is no longer scheduled.")
        appt.scheduled_start, appt.scheduled_end = start, end
        title = "Your visit was moved"
        preview = "Your doctor accepted the new time you asked for."
    else:
        link, provider = None, None
        if req.appointment_type == "teleconsultation":
            meeting = provision_meeting(start, end)
            link, provider = meeting.link, meeting.provider
        appt = Appointment(
            patient_id=req.patient_id,
            doctor_id=doctor.id,
            hospital_id=doctor.hospital_id,
            scheduled_start=start,
            scheduled_end=end,
            appointment_type=req.appointment_type,
            reason=req.reason or "Follow-up visit",
            is_follow_up=True,
            teleconsultation_link=link,
            meeting_provider=provider,
            is_demo=patient.is_demo if patient else False,
        )
        db.add(appt)
        db.flush()
        req.appointment_id = appt.id
        title = "Follow-up confirmed"
        preview = "Your doctor accepted your follow-up request."

    req.status = "accepted"
    req.responded_at = datetime.now(timezone.utc)

    # Other requests for the same time can no longer be met
    for other in (
        db.query(AppointmentRequest)
        .filter(
            AppointmentRequest.doctor_id == doctor.id,
            AppointmentRequest.status == "pending",
            AppointmentRequest.id != req.id,
            AppointmentRequest.requested_start < end,
            AppointmentRequest.requested_end > start,
        )
        .all()
    ):
        other.status = "declined"
        other.doctor_response = "That time was given to another visit. Please pick another free slot."
        other.responded_at = datetime.now(timezone.utc)
        other_patient = db.get(Patient, other.patient_id)
        if other_patient:
            _notify(db, other_patient.user_id, "Please pick another time", "The time you asked for is no longer free.", "/patient/appointments")

    if patient:
        _notify(db, patient.user_id, title, preview, "/patient/appointments")
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=req.patient_id,
        event_type="appointment_request_accept",
        resource_type="appointment_request",
        resource_id=req.id,
        action=f"accept_{req.kind}",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return _serialise(db, req)


@router.post("/appointment-requests/{request_id}/decline")
def decline_appointment_request(
    request_id: uuid.UUID,
    payload: AppointmentRequestDecline,
    request: Request,
    doctor: Doctor = Depends(require_verified_doctor),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = _doctor_request(db, request_id, doctor)
    req.status = "declined"
    req.doctor_response = (payload.reason or "").strip() or None
    req.responded_at = datetime.now(timezone.utc)
    patient = db.get(Patient, req.patient_id)
    if patient:
        _notify(
            db,
            patient.user_id,
            "Request declined",
            "Your doctor could not take that time. Your scheduled visit is unchanged." if req.kind == "reschedule" else "Your doctor could not take that time. Please pick another.",
            "/patient/appointments",
        )
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=req.patient_id,
        event_type="appointment_request_decline",
        resource_type="appointment_request",
        resource_id=req.id,
        action=f"decline_{req.kind}",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return _serialise(db, req)


@router.post("/appointment-requests/{request_id}/cancel")
def cancel_appointment_request(
    request_id: uuid.UUID,
    user: User = Depends(require_roles(UserRole.PATIENT)),
    db: Session = Depends(get_db),
):
    patient = db.query(Patient).filter(Patient.user_id == user.id).first()
    req = db.get(AppointmentRequest, request_id)
    if not req or not patient or req.patient_id != patient.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Request not found.")
    if req.status != "pending":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This request was already answered.")
    req.status = "cancelled"
    req.responded_at = datetime.now(timezone.utc)
    db.commit()
    return _serialise(db, req)
