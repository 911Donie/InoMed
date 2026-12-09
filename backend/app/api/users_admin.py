from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.audit import AuditLog, SystemConfig
from app.models.care_and_ai import EducationArticle
from app.models.enums import UserRole, VerificationStatus
from app.models.organization import Doctor, DoctorVerificationRequest, Hospital
from app.models.user import User, UserSession
from app.schemas.auth import AdminUserStatusUpdate, DoctorVerificationReview, RoleSummary
from app.schemas.care import EducationArticleCreate
from app.security.permissions import get_client_ip, require_roles
from app.services.audit import log_audit_event

router = APIRouter(prefix="/admin", tags=["System Administration"])


@router.get("/overview")
def admin_system_overview(
    user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    """Operational metrics only. Never exposes patient clinical records."""
    return {
        "system_status": "healthy",
        "total_users": db.query(User).count(),
        "pending_doctor_verifications": db.query(DoctorVerificationRequest)
        .filter(DoctorVerificationRequest.status == VerificationStatus.PENDING.value)
        .count(),
        "pending_hospitals": db.query(Hospital)
        .filter(Hospital.verification_status == VerificationStatus.PENDING.value)
        .count(),
        "active_sessions": db.query(UserSession).filter(UserSession.is_revoked.is_(False)).count(),
        "security_denials_count": db.query(AuditLog).filter(AuditLog.outcome == "denied").count(),
        "published_articles": db.query(EducationArticle).filter(EducationArticle.is_published.is_(True)).count(),
        "clinical_access_notice": "System administrators do not have unrestricted access to clinical records.",
    }


@router.get("/users")
def list_users(
    role: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    user: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    q = db.query(User)
    if role:
        q = q.filter(User.role == role)
    if status_filter:
        q = q.filter(User.status == status_filter)
    total = q.count()
    items = q.order_by(desc(User.created_at)).offset((page - 1) * page_size).limit(page_size).all()
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": str(u.id),
                "email": u.email,
                "full_name": u.full_name,
                "role": u.role,
                "status": u.status,
                "mfa_enabled": u.mfa_enabled,
                "is_demo": u.is_demo,
                "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
                "created_at": u.created_at.isoformat(),
            }
            for u in items
        ],
    }


@router.patch("/users/{target_user_id}/status")
def update_user_status(
    target_user_id: uuid.UUID,
    payload: AdminUserStatusUpdate,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    target = db.get(User, target_user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if target.id == admin.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot suspend your own administrator account.")

    target.status = payload.status
    if payload.status == "suspended":
        db.query(UserSession).filter(UserSession.user_id == target.id, UserSession.is_revoked.is_(False)).update(
            {"is_revoked": True}
        )

    log_audit_event(
        db,
        actor_user_id=admin.id,
        actor_role=admin.role,
        event_type="admin_user_status",
        resource_type="user",
        resource_id=target.id,
        action=f"set_status_{payload.status}",
        outcome="success",
        ip_address=get_client_ip(request),
        metadata={"reason": payload.reason},
    )
    db.commit()
    return {"id": str(target.id), "status": target.status}


@router.get("/doctor-verifications")
def list_doctor_verifications(
    status_filter: str | None = Query(default=None, alias="status"),
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    q = db.query(DoctorVerificationRequest, Doctor, User).join(Doctor, DoctorVerificationRequest.doctor_id == Doctor.id).join(
        User, Doctor.user_id == User.id
    )
    if status_filter:
        q = q.filter(DoctorVerificationRequest.status == status_filter)
    rows = q.order_by(desc(DoctorVerificationRequest.created_at)).all()
    return [
        {
            "id": str(req.id),
            "doctor_id": str(doc.id),
            "doctor_name": usr.full_name,
            "email": usr.email,
            "specialisation": doc.specialisation,
            "qualifications": doc.qualifications,
            "submitted_license_number": req.submitted_license_number,
            "submitted_authority": req.submitted_authority,
            "supporting_notes": req.supporting_notes,
            "status": req.status,
            "review_notes": req.review_notes,
            "created_at": req.created_at.isoformat(),
        }
        for req, doc, usr in rows
    ]


@router.post("/doctor-verifications/{request_id}/review")
def review_doctor_verification(
    request_id: uuid.UUID,
    payload: DoctorVerificationReview,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    ver_req = db.get(DoctorVerificationRequest, request_id)
    if not ver_req:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Verification request not found.")
    doctor = db.get(Doctor, ver_req.doctor_id)
    if not doctor:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Doctor not found.")

    ver_req.status = payload.decision
    ver_req.reviewed_by_user_id = admin.id
    ver_req.review_notes = payload.review_notes
    ver_req.reviewed_at = datetime.now(timezone.utc)
    doctor.verification_status = payload.decision

    log_audit_event(
        db,
        actor_user_id=admin.id,
        actor_role=admin.role,
        event_type="admin_doctor_verification",
        resource_type="doctor",
        resource_id=doctor.id,
        action=f"verification_{payload.decision}",
        outcome="success",
        ip_address=get_client_ip(request),
        metadata={"request_id": str(ver_req.id)},
    )
    db.commit()
    return {"id": str(ver_req.id), "doctor_id": str(doctor.id), "status": doctor.verification_status}


@router.get("/hospitals")
def list_hospitals_admin(
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    hospitals = db.query(Hospital).order_by(desc(Hospital.created_at)).all()
    return [
        {
            "id": str(h.id),
            "name": h.name,
            "registration_number": h.registration_number,
            "hospital_type": h.hospital_type,
            "city": h.city,
            "state": h.state,
            "verification_status": h.verification_status,
            "is_rural_clinic": h.is_rural_clinic,
            "is_demo": h.is_demo,
        }
        for h in hospitals
    ]


@router.post("/hospitals/{hospital_id}/verify")
def verify_hospital(
    hospital_id: uuid.UUID,
    payload: DoctorVerificationReview,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    hospital = db.get(Hospital, hospital_id)
    if not hospital:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hospital not found.")
    hospital.verification_status = payload.decision
    log_audit_event(
        db,
        actor_user_id=admin.id,
        actor_role=admin.role,
        event_type="admin_hospital_verification",
        resource_type="hospital",
        resource_id=hospital.id,
        action=f"hospital_{payload.decision}",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"id": str(hospital.id), "verification_status": hospital.verification_status}


@router.get("/security-events")
def list_security_events(
    outcome: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if outcome:
        q = q.filter(AuditLog.outcome == outcome)
    logs = q.order_by(desc(AuditLog.created_at)).limit(limit).all()
    return [
        {
            "id": str(a.id),
            "actor_user_id": str(a.actor_user_id) if a.actor_user_id else None,
            "actor_role": a.actor_role,
            "event_type": a.event_type,
            "resource_type": a.resource_type,
            "action": a.action,
            "outcome": a.outcome,
            "ip_address": a.ip_address,
            "created_at": a.created_at.isoformat(),
        }
        for a in logs
    ]


@router.get("/roles", response_model=list[RoleSummary])
def get_roles_matrix(admin: User = Depends(require_roles(UserRole.ADMIN))):
    return [
        RoleSummary(role=UserRole.PATIENT, permissions=["view_own_ehr", "download_own_documents", "manage_consent", "request_record_correction", "book_appointments"]),
        RoleSummary(role=UserRole.DOCTOR, permissions=["access_assigned_patients_when_verified", "create_and_amend_own_records", "prescribe_with_versioning", "review_ai_insights"]),
        RoleSummary(role=UserRole.HOSPITAL_ADMIN, permissions=["manage_departments", "coordinate_admissions", "verify_institutional_doctors", "view_admitted_patients_only"]),
        RoleSummary(role=UserRole.ADMIN, permissions=["verify_doctors_and_hospitals", "suspend_accounts", "view_security_metadata", "manage_education_content", "no_unrestricted_clinical_access"]),
    ]


@router.get("/configs")
def get_system_configs(admin: User = Depends(require_roles(UserRole.ADMIN)), db: Session = Depends(get_db)):
    configs = db.query(SystemConfig).all()
    return [{"key": c.key, "value": c.value_json, "description": c.description} for c in configs]


@router.put("/configs/{key}")
def upsert_system_config(
    key: str,
    body: dict,
    request: Request,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    cfg = db.get(SystemConfig, key)
    if not cfg:
        cfg = SystemConfig(key=key, value_json=body.get("value", {}), description=body.get("description"), updated_by_user_id=admin.id)
        db.add(cfg)
    else:
        cfg.value_json = body.get("value", {})
        cfg.description = body.get("description", cfg.description)
        cfg.updated_by_user_id = admin.id
    log_audit_event(
        db,
        actor_user_id=admin.id,
        actor_role=admin.role,
        event_type="admin_config_update",
        resource_type="system_config",
        resource_id=key,
        action="upsert_config",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"key": cfg.key, "value": cfg.value_json}


@router.post("/education-articles", status_code=status.HTTP_201_CREATED)
def create_education_article(
    payload: EducationArticleCreate,
    admin: User = Depends(require_roles(UserRole.ADMIN)),
    db: Session = Depends(get_db),
):
    if db.query(EducationArticle).filter(EducationArticle.slug == payload.slug).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Article slug already exists.")
    art = EducationArticle(**payload.model_dump())
    db.add(art)
    db.commit()
    db.refresh(art)
    return {"id": str(art.id), "slug": art.slug}

