from datetime import datetime, timezone
from typing import Callable
import uuid

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.database.session import apply_rls_context, get_db
from app.models.enums import (
    AccountStatus,
    ConsentStatus,
    RelationshipStatus,
    UserRole,
    VerificationStatus,
)
from app.models.organization import Doctor, Hospital, HospitalAdmission, Patient
from app.models.relationship import ConsentRecord, DoctorPatientRelationship
from app.models.user import User, UserSession
from app.security.auth import decode_access_token
from app.services.audit import log_audit_event

bearer_scheme = HTTPBearer(auto_error=False)


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided.",
        )

    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session token has expired.",
        )
    except jwt.PyJWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )

    if payload.get("type") != "access" or payload.get("mfa_pending"):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Multi-factor authentication verification required.",
        )

    try:
        user_id = uuid.UUID(payload["sub"])
        session_id = uuid.UUID(payload["sid"])
    except (KeyError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Malformed token payload.")

    session_obj = db.get(UserSession, session_id)
    now = datetime.now(timezone.utc)
    if not session_obj or session_obj.user_id != user_id or session_obj.is_revoked:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session is invalid or revoked.")

    expires_at = session_obj.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session has expired.")

    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User account not found.")
    if user.status == AccountStatus.SUSPENDED.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is suspended.")

    apply_rls_context(db, user.id, user.role)
    request.state.session_id = session_id
    return user


def require_roles(*allowed_roles: UserRole) -> Callable:
    allowed = {r.value for r in allowed_roles}

    def dependency(
        request: Request,
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        if user.role not in allowed:
            log_audit_event(
                db,
                actor_user_id=user.id,
                actor_role=user.role,
                event_type="access_denied",
                resource_type="endpoint",
                resource_id=request.url.path,
                action=request.method,
                outcome="denied",
                ip_address=get_client_ip(request),
                metadata={"required_roles": list(allowed)},
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return user

    return dependency


def require_verified_doctor(
    request: Request,
    user: User = Depends(require_roles(UserRole.DOCTOR)),
    db: Session = Depends(get_db),
) -> Doctor:
    doctor = db.query(Doctor).filter(Doctor.user_id == user.id).first()
    if not doctor:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor profile not found.")
    if doctor.verification_status != VerificationStatus.APPROVED.value:
        log_audit_event(
            db,
            actor_user_id=user.id,
            actor_role=user.role,
            event_type="access_denied",
            resource_type="clinical_portal",
            resource_id=str(doctor.id),
            action="access_clinical_function",
            outcome="denied",
            ip_address=get_client_ip(request),
            metadata={"reason": f"doctor_verification_status={doctor.verification_status}"},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Doctor credentials must be verified and approved before accessing clinical functions.",
        )
    return doctor


def get_hospital_for_admin(
    user: User = Depends(require_roles(UserRole.HOSPITAL_ADMIN)),
    db: Session = Depends(get_db),
) -> Hospital:
    hospital = db.query(Hospital).filter(Hospital.admin_user_id == user.id).first()
    if not hospital:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital profile not found for this account.")
    return hospital


def assert_patient_access(
    db: Session,
    *,
    user: User,
    patient_id: uuid.UUID,
    request: Request | None = None,
    require_write: bool = False,
) -> Patient:
    """
    Central authorisation guard for patient clinical records.
    - Patients can view their own EHR, never write doctor-authored records.
    - Verified doctors can access only patients with an active care relationship or granted consent.
    - Hospital admins can access only if an active admission or hospital-scoped consent exists (and never write doctor notes).
    - System admins do NOT have automatic access to clinical records.
    """
    patient = db.get(Patient, patient_id)
    if not patient:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Patient record not found.")

    ip = get_client_ip(request) if request else None
    now = datetime.now(timezone.utc)

    if user.role == UserRole.PATIENT.value:
        if patient.user_id == user.id and not require_write:
            return patient
        _deny_and_audit(db, user, patient.id, "patient_ehr", "read" if not require_write else "write", ip, "patient_ownership_or_write_blocked")

    if user.role == UserRole.DOCTOR.value:
        doctor = db.query(Doctor).filter(Doctor.user_id == user.id).first()
        if not doctor or doctor.verification_status != VerificationStatus.APPROVED.value:
            _deny_and_audit(db, user, patient.id, "patient_ehr", "access", ip, "unverified_doctor")

        rel = (
            db.query(DoctorPatientRelationship)
            .filter(
                DoctorPatientRelationship.doctor_id == doctor.id,
                DoctorPatientRelationship.patient_id == patient.id,
                DoctorPatientRelationship.status == RelationshipStatus.ACTIVE.value,
                or_(DoctorPatientRelationship.expires_at.is_(None), DoctorPatientRelationship.expires_at > now),
            )
            .first()
        )
        consent = (
            db.query(ConsentRecord)
            .filter(
                ConsentRecord.patient_id == patient.id,
                ConsentRecord.granted_to_doctor_id == doctor.id,
                ConsentRecord.status == ConsentStatus.GRANTED.value,
                or_(ConsentRecord.expires_at.is_(None), ConsentRecord.expires_at > now),
            )
            .first()
        )
        if rel:
            if require_write and not rel.can_create_records:
                _deny_and_audit(db, user, patient.id, "patient_ehr", "write", ip, "relationship_read_only")
            return patient
        if consent and not require_write:
            return patient
        _deny_and_audit(db, user, patient.id, "patient_ehr", "access", ip, "no_active_doctor_patient_relationship")

    if user.role == UserRole.HOSPITAL_ADMIN.value:
        if require_write:
            _deny_and_audit(db, user, patient.id, "patient_ehr", "write", ip, "hospital_admin_cannot_author_clinical_records")
        hospital = db.query(Hospital).filter(Hospital.admin_user_id == user.id).first()
        if hospital:
            admission = (
                db.query(HospitalAdmission)
                .filter(
                    HospitalAdmission.hospital_id == hospital.id,
                    HospitalAdmission.patient_id == patient.id,
                    HospitalAdmission.status == "admitted",
                )
                .first()
            )
            hosp_consent = (
                db.query(ConsentRecord)
                .filter(
                    ConsentRecord.patient_id == patient.id,
                    ConsentRecord.granted_to_hospital_id == hospital.id,
                    ConsentRecord.status == ConsentStatus.GRANTED.value,
                    or_(ConsentRecord.expires_at.is_(None), ConsentRecord.expires_at > now),
                )
                .first()
            )
            if admission or hosp_consent:
                return patient
        _deny_and_audit(db, user, patient.id, "patient_ehr", "read", ip, "no_hospital_care_relationship")

    # System Admins are explicitly denied unrestricted clinical record access
    _deny_and_audit(db, user, patient.id, "patient_ehr", "access", ip, "role_lacks_clinical_authorisation")
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")


def authorised_patient_ids_for_doctor(db: Session, doctor: Doctor) -> set[uuid.UUID]:
    """Patients a doctor may currently read: active, unexpired care relationships plus granted, unexpired consents."""
    now = datetime.now(timezone.utc)
    rel_ids = {
        r.patient_id
        for r in db.query(DoctorPatientRelationship.patient_id).filter(
            DoctorPatientRelationship.doctor_id == doctor.id,
            DoctorPatientRelationship.status == RelationshipStatus.ACTIVE.value,
            or_(DoctorPatientRelationship.expires_at.is_(None), DoctorPatientRelationship.expires_at > now),
        )
    }
    consent_ids = {
        c.patient_id
        for c in db.query(ConsentRecord.patient_id).filter(
            ConsentRecord.granted_to_doctor_id == doctor.id,
            ConsentRecord.status == ConsentStatus.GRANTED.value,
            or_(ConsentRecord.expires_at.is_(None), ConsentRecord.expires_at > now),
        )
    }
    return rel_ids | consent_ids


def care_team_doctor_user_ids(db: Session, patient_id: uuid.UUID) -> set[uuid.UUID]:
    """User ids of verified doctors who are currently authorised for this patient (used for symptom alerts)."""
    now = datetime.now(timezone.utc)
    doctor_ids = {
        r.doctor_id
        for r in db.query(DoctorPatientRelationship.doctor_id).filter(
            DoctorPatientRelationship.patient_id == patient_id,
            DoctorPatientRelationship.status == RelationshipStatus.ACTIVE.value,
            or_(DoctorPatientRelationship.expires_at.is_(None), DoctorPatientRelationship.expires_at > now),
        )
    } | {
        c.granted_to_doctor_id
        for c in db.query(ConsentRecord.granted_to_doctor_id).filter(
            ConsentRecord.patient_id == patient_id,
            ConsentRecord.granted_to_doctor_id.is_not(None),
            ConsentRecord.status == ConsentStatus.GRANTED.value,
            or_(ConsentRecord.expires_at.is_(None), ConsentRecord.expires_at > now),
        )
    }
    if not doctor_ids:
        return set()
    return {
        d.user_id
        for d in db.query(Doctor).filter(
            Doctor.id.in_(doctor_ids), Doctor.verification_status == VerificationStatus.APPROVED.value
        )
    }


def assert_doctor_record_amendment_authority(
    db: Session,
    *,
    doctor: Doctor,
    creator_doctor_id: uuid.UUID,
    authorised_editor_doctor_id: uuid.UUID | None,
    patient_id: uuid.UUID,
    user: User,
    resource_type: str,
    resource_id: uuid.UUID,
    request: Request | None = None,
) -> None:
    """
    Non-negotiable record integrity check:
    A doctor can amend ONLY if they are the creator_doctor_id OR explicitly delegated via
    authorised_editor_doctor_id or an active delegated relationship from the creator doctor.
    Belonging to the same hospital is NEVER sufficient.
    """
    if doctor.id == creator_doctor_id:
        return
    if authorised_editor_doctor_id and doctor.id == authorised_editor_doctor_id:
        return

    delegated = (
        db.query(DoctorPatientRelationship)
        .filter(
            and_(
                DoctorPatientRelationship.doctor_id == doctor.id,
                DoctorPatientRelationship.patient_id == patient_id,
                DoctorPatientRelationship.delegated_from_doctor_id == creator_doctor_id,
                DoctorPatientRelationship.status == RelationshipStatus.ACTIVE.value,
                DoctorPatientRelationship.can_create_records.is_(True),
            )
        )
        .first()
    )
    if delegated:
        return

    ip = get_client_ip(request) if request else None
    _deny_and_audit(
        db,
        user,
        patient_id,
        resource_type,
        "amend",
        ip,
        f"doctor_{doctor.id}_not_author_or_delegate_for_{resource_id}",
    )


def _deny_and_audit(
    db: Session,
    user: User,
    patient_id: uuid.UUID,
    resource_type: str,
    action: str,
    ip: str | None,
    reason: str,
) -> None:
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient_id,
        event_type="access_denied",
        resource_type=resource_type,
        resource_id=str(patient_id),
        action=action,
        outcome="denied",
        ip_address=ip,
        metadata={"reason": reason},
    )
    db.commit()
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You are not authorised to access or modify this clinical resource.",
    )

