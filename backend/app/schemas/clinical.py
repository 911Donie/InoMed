from datetime import date, datetime
from typing import Any
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


class MedicalRecordCreate(BaseModel):
    patient_id: uuid.UUID
    consultation_id: uuid.UUID | None = None
    record_type: str = Field(min_length=2, max_length=64)
    title: str = Field(min_length=2, max_length=255)
    summary: str = Field(min_length=2)
    clinical_content: dict[str, Any] = Field(default_factory=dict)


class MedicalRecordAmend(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=255)
    summary: str = Field(min_length=2)
    clinical_content: dict[str, Any]
    amendment_reason: str = Field(min_length=3, max_length=500)


class MedicalRecordDelegateRequest(BaseModel):
    delegate_doctor_id: uuid.UUID
    reason: str = Field(min_length=3, max_length=500)


class MedicalRecordVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    medical_record_id: uuid.UUID
    version_number: int
    editor_doctor_id: uuid.UUID
    title: str
    summary: str
    clinical_content: dict[str, Any]
    amendment_reason: str | None
    signature_hash: str | None
    created_at: datetime


class MedicalRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    patient_id: uuid.UUID
    creator_doctor_id: uuid.UUID
    creator_doctor_name: str | None = None
    authorised_editor_doctor_id: uuid.UUID | None
    hospital_id: uuid.UUID | None
    consultation_id: uuid.UUID | None
    record_type: str
    title: str
    summary: str
    clinical_content: dict[str, Any]
    version_number: int
    status: str
    digital_signature_status: str
    signature_hash: str | None
    is_demo: bool
    created_at: datetime
    updated_at: datetime
    versions: list[MedicalRecordVersionOut] = []


class CorrectionRequestCreate(BaseModel):
    requested_changes: str = Field(min_length=5, max_length=2000)


class CorrectionRequestReview(BaseModel):
    status: str = Field(pattern="^(under_review|resolved_amended|rejected)$")
    reviewer_response: str = Field(min_length=3, max_length=1000)


class CorrectionRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    medical_record_id: uuid.UUID
    patient_id: uuid.UUID
    requested_changes: str
    status: str
    reviewed_by_doctor_id: uuid.UUID | None
    reviewer_response: str | None
    created_at: datetime
    updated_at: datetime


class PrescriptionItemIn(BaseModel):
    medication_name: str = Field(min_length=2, max_length=200)
    dosage: str = Field(min_length=1, max_length=100)
    frequency: str = Field(min_length=1, max_length=100)
    duration_days: int = Field(ge=1, le=365)
    route: str = "oral"
    special_instructions: str | None = None
    purpose: str | None = Field(default=None, max_length=255)
    food_timing: str | None = Field(default=None, pattern="^(before_food|after_food|with_food|empty_stomach|any)$")
    timing_slots: list[str] | None = None
    side_effects: str | None = Field(default=None, max_length=2000)
    precautions: str | None = Field(default=None, max_length=2000)

    @field_validator("timing_slots")
    @classmethod
    def _validate_slots(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return v
        allowed = ["morning", "afternoon", "evening", "night"]
        bad = [s for s in v if s not in allowed]
        if bad:
            raise ValueError(f"Invalid timing slot(s): {', '.join(bad)}")
        # de-duplicate while keeping clinical day order
        return [s for s in allowed if s in v]


class PrescriptionItemOut(PrescriptionItemIn):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class PrescriptionCreate(BaseModel):
    patient_id: uuid.UUID
    consultation_id: uuid.UUID | None = None
    diagnosis_reference: str | None = None
    instructions: str | None = None
    valid_until: date | None = None
    items: list[PrescriptionItemIn] = Field(min_length=1)
    safety_override_reason: str | None = Field(default=None, min_length=5, max_length=500)


class PrescriptionAmend(BaseModel):
    diagnosis_reference: str | None = None
    instructions: str | None = None
    valid_until: date | None = None
    amendment_reason: str = Field(min_length=3, max_length=500)
    items: list[PrescriptionItemIn] = Field(min_length=1)
    safety_override_reason: str | None = Field(default=None, min_length=5, max_length=500)
    # The editor's getTimezoneOffset(): ticks from that local day onwards move to the new version
    tz_offset_minutes: int = Field(default=0, ge=-840, le=840)


class PrescriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    prescription_group_id: uuid.UUID
    parent_prescription_id: uuid.UUID | None
    patient_id: uuid.UUID
    creator_doctor_id: uuid.UUID
    creator_doctor_name: str | None = None
    authorised_editor_doctor_id: uuid.UUID | None
    version_number: int
    status: str
    diagnosis_reference: str | None
    instructions: str | None
    amendment_reason: str | None
    digital_signature_status: str
    signature_hash: str | None
    valid_until: date | None
    is_demo: bool
    created_at: datetime
    updated_at: datetime
    items: list[PrescriptionItemOut] = []


class ConsultationCreate(BaseModel):
    patient_id: uuid.UUID
    appointment_id: uuid.UUID | None = None
    chief_complaint: str = Field(min_length=2)
    clinical_notes: str = Field(min_length=2)
    assessment: str | None = None
    treatment_plan: str | None = None
    follow_up_date: date | None = None


class DiagnosisCreate(BaseModel):
    patient_id: uuid.UUID
    consultation_id: uuid.UUID | None = None
    icd10_code: str | None = None
    condition_name: str = Field(min_length=2, max_length=255)
    severity: str = Field(default="moderate", pattern="^(mild|moderate|severe)$")
    clinical_status: str = Field(default="active", pattern="^(active|resolved|chronic)$")
    diagnosed_date: date
    notes: str | None = None


class AllergyCreate(BaseModel):
    patient_id: uuid.UUID
    allergen: str = Field(min_length=2, max_length=150)
    reaction: str = Field(min_length=2, max_length=255)
    severity: str = Field(default="moderate", pattern="^(mild|moderate|severe)$")
    recorded_at: date


class VitalMeasurementCreate(BaseModel):
    patient_id: uuid.UUID
    systolic_bp: int | None = Field(default=None, ge=50, le=280)
    diastolic_bp: int | None = Field(default=None, ge=30, le=180)
    heart_rate_bpm: int | None = Field(default=None, ge=25, le=240)
    blood_glucose_mg_dl: float | None = Field(default=None, ge=20, le=900)
    total_cholesterol_mg_dl: float | None = Field(default=None, ge=50, le=700)
    weight_kg: float | None = Field(default=None, ge=1, le=400)
    height_cm: float | None = Field(default=None, ge=30, le=260)
    spo2_percent: float | None = Field(default=None, ge=40, le=100)
    temperature_c: float | None = Field(default=None, ge=30, le=45)
    source: str = "clinic_visit"


class LabResultCreate(BaseModel):
    patient_id: uuid.UUID
    test_name: str = Field(min_length=2, max_length=150)
    test_category: str = Field(min_length=2, max_length=100)
    result_value: float | None = None
    result_text: str = Field(min_length=1, max_length=255)
    unit: str | None = None
    reference_range_low: float | None = None
    reference_range_high: float | None = None
    reference_range_text: str | None = None
    is_abnormal: bool = False
    lab_name: str | None = None
    collected_at: datetime

