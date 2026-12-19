from datetime import date, datetime
from typing import Any
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import UserRole


class RegisterPatientRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    phone_number: str | None = Field(default=None, max_length=32)
    preferred_language: str = Field(default="en", pattern="^(en|ta|hi)$")
    date_of_birth: date | None = None
    biological_sex: str = "unknown"
    blood_group: str = "unknown"
    district: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None


class RegisterDoctorRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    phone_number: str | None = Field(default=None, max_length=32)
    preferred_language: str = Field(default="en", pattern="^(en|ta|hi)$")
    medical_license_number: str = Field(min_length=4, max_length=100)
    licensing_authority: str = Field(min_length=3, max_length=200)
    specialisation: str = Field(min_length=2, max_length=150)
    qualifications: str = Field(min_length=2, max_length=255)
    years_of_experience: int = Field(default=0, ge=0, le=80)
    hospital_id: uuid.UUID | None = None


class RegisterHospitalRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    phone_number: str | None = None
    hospital_name: str = Field(min_length=2, max_length=255)
    registration_number: str = Field(min_length=3, max_length=100)
    hospital_type: str = "multi_specialty"
    address: str = Field(min_length=5)
    city: str = Field(min_length=2, max_length=100)
    state: str = Field(min_length=2, max_length=100)
    hospital_phone: str = Field(min_length=6, max_length=32)
    hospital_email: EmailStr
    is_rural_clinic: bool = False


class SetupAdminRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=200)
    phone_number: str | None = Field(default=None, max_length=32)
    preferred_language: str = Field(default="en", pattern="^(en|ta|hi)$")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class MFAVerifyRequest(BaseModel):
    mfa_token: str
    code: str = Field(min_length=6, max_length=8)


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class MFASetupConfirmRequest(BaseModel):
    code: str = Field(min_length=6, max_length=8)


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    phone_number: str | None
    role: str
    status: str
    mfa_enabled: bool
    preferred_language: str
    is_demo: bool
    last_login_at: datetime | None
    created_at: datetime
    patient_id: uuid.UUID | None = None
    doctor_id: uuid.UUID | None = None
    doctor_verification_status: str | None = None
    hospital_id: uuid.UUID | None = None


class TokenResponse(BaseModel):
    access_token: str | None = None
    refresh_token: str | None = None
    token_type: str = "bearer"
    expires_in: int | None = None
    mfa_required: bool = False
    mfa_token: str | None = None
    user: UserProfileResponse | None = None


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=200)
    phone_number: str | None = None
    preferred_language: str | None = Field(default=None, pattern="^(en|ta|hi)$")
    address: str | None = None
    district: str | None = None
    emergency_contact_name: str | None = None
    emergency_contact_phone: str | None = None
    emergency_contact_relation: str | None = None
    family_history_notes: str | None = None
    lifestyle_factors: dict[str, Any] | None = None


class AdminUserStatusUpdate(BaseModel):
    status: str = Field(pattern="^(active|suspended)$")
    reason: str = Field(min_length=3, max_length=500)


class DoctorVerificationReview(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    review_notes: str | None = None


class RoleSummary(BaseModel):
    role: UserRole
    permissions: list[str]

