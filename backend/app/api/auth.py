from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
import jwt
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import get_db
from app.models.enums import AccountStatus, UserRole, VerificationStatus
from app.models.organization import Doctor, DoctorVerificationRequest, Hospital, Patient
from app.models.user import PasswordResetToken, User, UserSession
from app.schemas.auth import (
    LoginRequest,
    MFASetupConfirmRequest,
    MFAVerifyRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    RefreshTokenRequest,
    RegisterDoctorRequest,
    RegisterHospitalRequest,
    RegisterPatientRequest,
    SetupAdminRequest,
    TokenResponse,
    UpdateProfileRequest,
    UserProfileResponse,
)
from app.security.auth import (
    create_access_token,
    decode_access_token,
    generate_totp_secret,
    get_totp_provisioning_uri,
    login_rate_limiter,
    verify_totp_code,
)
from app.security.crypto import (
    decrypt_text,
    encrypt_text,
    generate_secure_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.security.permissions import get_client_ip, get_current_user
from app.services.audit import log_audit_event

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _dev_credentials_path() -> Path:
    return get_settings().resolved_storage_path / "dev_credentials.json"


def _load_dev_credentials() -> dict[str, str]:
    if get_settings().APP_ENV != "development":
        return {}
    path = _dev_credentials_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save_dev_credential(email: str, password: str) -> None:
    if get_settings().APP_ENV != "development":
        return
    path = _dev_credentials_path()
    data = _load_dev_credentials()
    data[email.lower().strip()] = password
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _build_user_profile(db: Session, user: User) -> UserProfileResponse:
    patient_id = None
    doctor_id = None
    doctor_verification_status = None
    hospital_id = None

    if user.role == UserRole.PATIENT.value:
        p = db.query(Patient).filter(Patient.user_id == user.id).first()
        if p:
            patient_id = p.id
    elif user.role == UserRole.DOCTOR.value:
        d = db.query(Doctor).filter(Doctor.user_id == user.id).first()
        if d:
            doctor_id = d.id
            doctor_verification_status = d.verification_status
            hospital_id = d.hospital_id
    elif user.role == UserRole.HOSPITAL_ADMIN.value:
        h = db.query(Hospital).filter(Hospital.admin_user_id == user.id).first()
        if h:
            hospital_id = h.id

    return UserProfileResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone_number=user.phone_number,
        role=user.role,
        status=user.status,
        mfa_enabled=user.mfa_enabled,
        preferred_language=user.preferred_language,
        is_demo=user.is_demo,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        patient_id=patient_id,
        doctor_id=doctor_id,
        doctor_verification_status=doctor_verification_status,
        hospital_id=hospital_id,
    )


def _issue_session_tokens(db: Session, user: User, request: Request) -> TokenResponse:
    settings = get_settings()
    raw_refresh = generate_secure_token(32)
    session = UserSession(
        user_id=user.id,
        refresh_token_hash=hash_token(raw_refresh),
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("User-Agent", "")[:500],
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(session)
    db.flush()

    access_token = create_access_token(user.id, user.role, session.id, mfa_pending=False)
    user.last_login_at = datetime.now(timezone.utc)

    return TokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        mfa_required=False,
        user=_build_user_profile(db, user),
    )


@router.post("/register/patient", response_model=UserProfileResponse, status_code=status.HTTP_201_CREATED)
def register_patient(payload: RegisterPatientRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        phone_number=payload.phone_number,
        password_hash=hash_password(payload.password),
        role=UserRole.PATIENT.value,
        status=AccountStatus.ACTIVE.value,
        preferred_language=payload.preferred_language,
    )
    db.add(user)
    db.flush()

    mrn = f"UC-PAT-{str(uuid.uuid4())[:8].upper()}"
    patient = Patient(
        user_id=user.id,
        medical_record_number=mrn,
        date_of_birth=payload.date_of_birth,
        biological_sex=payload.biological_sex,
        blood_group=payload.blood_group,
        district=payload.district,
        emergency_contact_name=payload.emergency_contact_name,
        emergency_contact_phone=payload.emergency_contact_phone,
    )
    db.add(patient)
    db.flush()

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        patient_id=patient.id,
        event_type="auth_register",
        resource_type="user",
        resource_id=user.id,
        action="register_patient",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)
    _save_dev_credential(email, payload.password)
    return _build_user_profile(db, user)


@router.post("/register/doctor", response_model=UserProfileResponse, status_code=status.HTTP_201_CREATED)
def register_doctor(payload: RegisterDoctorRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")
    if db.query(Doctor).filter(Doctor.medical_license_number == payload.medical_license_number.strip()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Medical license number already registered.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        phone_number=payload.phone_number,
        password_hash=hash_password(payload.password),
        role=UserRole.DOCTOR.value,
        status=AccountStatus.ACTIVE.value,
        preferred_language=payload.preferred_language,
    )
    db.add(user)
    db.flush()

    doctor = Doctor(
        user_id=user.id,
        hospital_id=payload.hospital_id,
        medical_license_number=payload.medical_license_number.strip(),
        licensing_authority=payload.licensing_authority.strip(),
        specialisation=payload.specialisation.strip(),
        qualifications=payload.qualifications.strip(),
        years_of_experience=payload.years_of_experience,
        verification_status=VerificationStatus.PENDING.value,
    )
    db.add(doctor)
    db.flush()

    req = DoctorVerificationRequest(
        doctor_id=doctor.id,
        submitted_license_number=doctor.medical_license_number,
        submitted_authority=doctor.licensing_authority,
        supporting_notes="Initial credential submission during registration.",
        status=VerificationStatus.PENDING.value,
    )
    db.add(req)

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        event_type="auth_register",
        resource_type="doctor",
        resource_id=doctor.id,
        action="register_doctor_pending_verification",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)
    _save_dev_credential(email, payload.password)
    return _build_user_profile(db, user)


@router.post("/register/hospital", response_model=UserProfileResponse, status_code=status.HTTP_201_CREATED)
def register_hospital(payload: RegisterHospitalRequest, request: Request, db: Session = Depends(get_db)):
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")
    if db.query(Hospital).filter(Hospital.registration_number == payload.registration_number.strip()).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Hospital registration number already exists.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        phone_number=payload.phone_number,
        password_hash=hash_password(payload.password),
        role=UserRole.HOSPITAL_ADMIN.value,
        status=AccountStatus.ACTIVE.value,
    )
    db.add(user)
    db.flush()

    hospital = Hospital(
        admin_user_id=user.id,
        name=payload.hospital_name.strip(),
        registration_number=payload.registration_number.strip(),
        hospital_type=payload.hospital_type,
        address=payload.address,
        city=payload.city,
        state=payload.state,
        phone=payload.hospital_phone,
        email=payload.hospital_email.lower().strip(),
        verification_status=VerificationStatus.PENDING.value,
        is_rural_clinic=payload.is_rural_clinic,
    )
    db.add(hospital)
    db.flush()

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        event_type="auth_register",
        resource_type="hospital",
        resource_id=hospital.id,
        action="register_hospital",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)
    _save_dev_credential(email, payload.password)
    return _build_user_profile(db, user)


@router.get("/setup-status")
def get_setup_status(db: Session = Depends(get_db)):
    admin_exists = db.query(User).filter(User.role == UserRole.ADMIN.value).first() is not None
    return {"admin_exists": admin_exists}


@router.post("/setup-admin", response_model=UserProfileResponse, status_code=status.HTTP_201_CREATED)
def setup_initial_admin(payload: SetupAdminRequest, request: Request, db: Session = Depends(get_db)):
    if db.query(User).filter(User.role == UserRole.ADMIN.value).first():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="An administrator account already exists.",
        )
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
        phone_number=payload.phone_number,
        password_hash=hash_password(payload.password),
        role=UserRole.ADMIN.value,
        status=AccountStatus.ACTIVE.value,
        preferred_language=payload.preferred_language,
    )
    db.add(user)
    db.flush()

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        event_type="auth_register",
        resource_type="user",
        resource_id=user.id,
        action="setup_initial_admin",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)
    _save_dev_credential(email, payload.password)
    return _build_user_profile(db, user)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ip = get_client_ip(request)
    email = payload.email.lower().strip()
    rate_key = f"{ip}:{email}"

    allowed, retry_after = login_rate_limiter.check_and_record(rate_key)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many login attempts. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        log_audit_event(
            db,
            actor_user_id=user.id if user else None,
            actor_role=user.role if user else "anonymous",
            event_type="auth_login",
            resource_type="session",
            action="login",
            outcome="denied",
            ip_address=ip,
            metadata={"reason": "invalid_credentials"},
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    if user.status == AccountStatus.SUSPENDED.value:
        log_audit_event(
            db,
            actor_user_id=user.id,
            actor_role=user.role,
            event_type="auth_login",
            resource_type="session",
            action="login",
            outcome="denied",
            ip_address=ip,
            metadata={"reason": "account_suspended"},
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Your account has been suspended.")

    login_rate_limiter.reset(rate_key)
    _save_dev_credential(email, payload.password)

    if user.mfa_enabled and user.mfa_secret_encrypted:
        temp_session = UserSession(
            user_id=user.id,
            refresh_token_hash=hash_token(generate_secure_token(24)),
            ip_address=ip,
            user_agent=request.headers.get("User-Agent", "")[:500],
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
        db.add(temp_session)
        db.flush()
        mfa_token = create_access_token(
            user.id,
            user.role,
            temp_session.id,
            mfa_pending=True,
            expires_delta=timedelta(minutes=5),
        )
        log_audit_event(
            db,
            actor_user_id=user.id,
            actor_role=user.role,
            event_type="auth_mfa_challenge",
            resource_type="session",
            resource_id=temp_session.id,
            action="mfa_challenge_issued",
            outcome="success",
            ip_address=ip,
        )
        db.commit()
        return TokenResponse(mfa_required=True, mfa_token=mfa_token)

    token_response = _issue_session_tokens(db, user, request)
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        event_type="auth_login",
        resource_type="session",
        action="login_success",
        outcome="success",
        ip_address=ip,
    )
    db.commit()
    return token_response


@router.post("/mfa/verify", response_model=TokenResponse)
def verify_mfa_login(payload: MFAVerifyRequest, request: Request, db: Session = Depends(get_db)):
    ip = get_client_ip(request)
    try:
        decoded = decode_access_token(payload.mfa_token)
    except jwt.PyJWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired MFA challenge token.")

    if decoded.get("type") != "mfa_challenge":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Token is not an MFA challenge.")

    user = db.get(User, uuid.UUID(decoded["sub"]))
    temp_session = db.get(UserSession, uuid.UUID(decoded["sid"]))
    if not user or not temp_session or temp_session.is_revoked:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="MFA session invalid.")

    if not user.mfa_secret_encrypted:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="MFA is not configured.")

    secret = decrypt_text(user.mfa_secret_encrypted)
    if not verify_totp_code(secret, payload.code):
        log_audit_event(
            db,
            actor_user_id=user.id,
            actor_role=user.role,
            event_type="auth_mfa",
            resource_type="session",
            action="mfa_verify",
            outcome="denied",
            ip_address=ip,
        )
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid MFA verification code.")

    temp_session.is_revoked = True
    token_response = _issue_session_tokens(db, user, request)
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        event_type="auth_login",
        resource_type="session",
        action="mfa_login_success",
        outcome="success",
        ip_address=ip,
    )
    db.commit()
    return token_response


@router.post("/mfa/setup")
def setup_mfa(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    secret = generate_totp_secret()
    user.mfa_secret_encrypted = encrypt_text(secret)
    user.mfa_enabled = False
    db.commit()
    return {
        "secret": secret,
        "provisioning_uri": get_totp_provisioning_uri(secret, user.email),
        "message": "Scan the provisioning URI in an authenticator app and confirm with a 6-digit code.",
    }


@router.post("/mfa/confirm")
def confirm_mfa(payload: MFASetupConfirmRequest, request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not user.mfa_secret_encrypted:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Initialize MFA setup first.")
    secret = decrypt_text(user.mfa_secret_encrypted)
    if not verify_totp_code(secret, payload.code):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid verification code.")
    user.mfa_enabled = True
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        event_type="auth_mfa",
        resource_type="user",
        resource_id=user.id,
        action="mfa_enabled",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"mfa_enabled": True}


@router.post("/refresh", response_model=TokenResponse)
def refresh_session(payload: RefreshTokenRequest, request: Request, db: Session = Depends(get_db)):
    token_hash = hash_token(payload.refresh_token)
    session = db.query(UserSession).filter(UserSession.refresh_token_hash == token_hash).first()
    now = datetime.now(timezone.utc)
    if not session or session.is_revoked:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token is invalid or revoked.")

    expires_at = session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token has expired.")

    user = db.get(User, session.user_id)
    if not user or user.status == AccountStatus.SUSPENDED.value:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account unavailable.")

    # Rotate refresh token
    session.is_revoked = True
    response = _issue_session_tokens(db, user, request)
    db.commit()
    return response


@router.post("/logout")
def logout(request: Request, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    sid = getattr(request.state, "session_id", None)
    if sid:
        session = db.get(UserSession, sid)
        if session:
            session.is_revoked = True
    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        event_type="auth_logout",
        resource_type="session",
        resource_id=sid,
        action="logout",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Logged out successfully."}


@router.post("/password-reset/request")
def request_password_reset(payload: PasswordResetRequest, request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    reset_token_for_dev = None
    if user:
        raw_token = generate_secure_token(32)
        prt = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
        )
        db.add(prt)
        log_audit_event(
            db,
            actor_user_id=user.id,
            actor_role=user.role,
            event_type="auth_password_reset",
            resource_type="user",
            resource_id=user.id,
            action="password_reset_requested",
            outcome="success",
            ip_address=get_client_ip(request),
        )
        db.commit()
        if settings.APP_ENV == "development":
            reset_token_for_dev = raw_token

    resp = {"message": "If an account exists for that email, a single-use password reset link has been issued."}
    if reset_token_for_dev:
        resp["dev_reset_token"] = reset_token_for_dev
    return resp


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirmRequest, request: Request, db: Session = Depends(get_db)):
    token_hash = hash_token(payload.token)
    prt = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == token_hash).first()
    now = datetime.now(timezone.utc)
    if not prt or prt.used_at is not None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or already used reset token.")

    expires_at = prt.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token has expired.")

    user = db.get(User, prt.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    user.password_hash = hash_password(payload.new_password)
    prt.used_at = now
    # Revoke all existing sessions on password reset
    db.query(UserSession).filter(UserSession.user_id == user.id, UserSession.is_revoked.is_(False)).update({"is_revoked": True})

    log_audit_event(
        db,
        actor_user_id=user.id,
        actor_role=user.role,
        event_type="auth_password_reset",
        resource_type="user",
        resource_id=user.id,
        action="password_reset_completed",
        outcome="success",
        ip_address=get_client_ip(request),
    )
    db.commit()
    _save_dev_credential(user.email, payload.new_password)
    return {"message": "Password updated successfully. Please log in again."}


@router.get("/dev-credentials")
def list_dev_credentials(db: Session = Depends(get_db)):
    if get_settings().APP_ENV != "development":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not available.")
    saved_passwords = _load_dev_credentials()
    users = db.query(User).order_by(User.created_at.asc()).all()
    doctor_statuses = {d.user_id: d.verification_status for d in db.query(Doctor).all()}
    hospital_statuses = {h.admin_user_id: h.verification_status for h in db.query(Hospital).all()}

    results = []
    for u in users:
        ver_status = doctor_statuses.get(u.id) or hospital_statuses.get(u.id)
        results.append({
            "id": str(u.id),
            "full_name": u.full_name,
            "email": u.email,
            "role": u.role,
            "verification_status": ver_status,
            "password": saved_passwords.get(u.email.lower()),
        })
    return results


@router.get("/me", response_model=UserProfileResponse)
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _build_user_profile(db, user)


@router.patch("/me", response_model=UserProfileResponse)
def update_me(payload: UpdateProfileRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.phone_number is not None:
        user.phone_number = payload.phone_number
    if payload.preferred_language is not None:
        user.preferred_language = payload.preferred_language

    if user.role == UserRole.PATIENT.value:
        patient = db.query(Patient).filter(Patient.user_id == user.id).first()
        if patient:
            for field in (
                "address",
                "district",
                "emergency_contact_name",
                "emergency_contact_phone",
                "emergency_contact_relation",
                "family_history_notes",
                "lifestyle_factors",
            ):
                val = getattr(payload, field)
                if val is not None:
                    setattr(patient, field, val)

    db.commit()
    db.refresh(user)
    _save_dev_credential(email, payload.password)
    return _build_user_profile(db, user)

