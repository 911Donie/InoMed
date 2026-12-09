from enum import Enum


class UserRole(str, Enum):
    PATIENT = "patient"
    DOCTOR = "doctor"
    ADMIN = "admin"
    HOSPITAL_ADMIN = "hospital_admin"


class AccountStatus(str, Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    PENDING_VERIFICATION = "pending_verification"


class VerificationStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class RelationshipStatus(str, Enum):
    ACTIVE = "active"
    REVOKED = "revoked"
    EXPIRED = "expired"


class ConsentStatus(str, Enum):
    GRANTED = "granted"
    REVOKED = "revoked"
    EXPIRED = "expired"


class AppointmentStatus(str, Enum):
    SCHEDULED = "scheduled"
    RESCHEDULED = "rescheduled"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class RecordStatus(str, Enum):
    DRAFT = "draft"
    FINALISED = "finalised"
    AMENDED = "amended"
    ARCHIVED = "archived"


class PrescriptionStatus(str, Enum):
    ACTIVE = "active"
    AMENDED = "amended"
    SUPERSEDED = "superseded"
    CANCELLED = "cancelled"


class CorrectionStatus(str, Enum):
    OPEN = "open"
    UNDER_REVIEW = "under_review"
    RESOLVED_AMENDED = "resolved_amended"
    REJECTED = "rejected"


class DocumentOrigin(str, Enum):
    CLINICIAN_VERIFIED = "clinician_verified"
    HOSPITAL_VERIFIED = "hospital_verified"
    PATIENT_SUBMITTED = "patient_submitted"


class PreventiveItemStatus(str, Enum):
    SUGGESTED = "suggested"
    APPROVED = "approved"
    CUSTOMISED = "customised"
    COMPLETED = "completed"
    DISMISSED = "dismissed"

