from datetime import date, datetime
from typing import Any
import uuid

from pydantic import BaseModel, ConfigDict, Field


class AppointmentCreate(BaseModel):
    doctor_id: uuid.UUID
    patient_id: uuid.UUID | None = None
    scheduled_start: datetime
    scheduled_end: datetime
    appointment_type: str = Field(default="in_person", pattern="^(in_person|teleconsultation|rural_clinic)$")
    reason: str = Field(min_length=3, max_length=1000)
    is_follow_up: bool = False
    priority: str = Field(default="routine", pattern="^(routine|soon|urgent)$")


class AppointmentUpdate(BaseModel):
    scheduled_start: datetime | None = None
    scheduled_end: datetime | None = None
    status: str | None = Field(default=None, pattern="^(scheduled|rescheduled|completed|cancelled)$")
    cancellation_reason: str | None = None
    # Doctor may attach a Google Meet link manually when automatic creation is not configured
    teleconsultation_link: str | None = Field(default=None, max_length=512)


class ConsentCreate(BaseModel):
    granted_to_doctor_id: uuid.UUID | None = None
    granted_to_hospital_id: uuid.UUID | None = None
    scope: str = "full_ehr_read_and_care"
    purpose: str = Field(min_length=3, max_length=500)
    expires_at: datetime | None = None


class MessageCreate(BaseModel):
    recipient_user_id: uuid.UUID
    patient_id: uuid.UUID | None = None
    subject: str = Field(min_length=2, max_length=255)
    body: str = Field(min_length=1, max_length=4000)


class ReminderCreate(BaseModel):
    patient_id: uuid.UUID | None = None
    reminder_type: str = Field(pattern="^(medication|diagnostic_test|follow_up|vaccination|preventive)$")
    title: str = Field(min_length=2, max_length=255)
    instructions: str = Field(min_length=2, max_length=1000)
    scheduled_for: datetime
    recurrence: str = "once"


class PreventivePlanCreate(BaseModel):
    patient_id: uuid.UUID
    title_en: str = Field(min_length=2, max_length=255)
    title_ta: str | None = None
    category: str = Field(min_length=2, max_length=64)
    description_en: str = Field(min_length=3)
    description_ta: str | None = None
    recommended_frequency: str = Field(min_length=2, max_length=100)
    due_date: date | None = None
    clinician_notes: str | None = None


class PreventivePlanReview(BaseModel):
    status: str = Field(pattern="^(approved|customised|completed|dismissed)$")
    clinician_notes: str | None = None
    due_date: date | None = None


class ChatTurn(BaseModel):
    role: str = Field(pattern="^(user|bot)$")
    text: str = Field(max_length=4000)


class AIAssistantQuery(BaseModel):
    question: str = Field(min_length=2, max_length=1500)
    language: str = Field(default="en", pattern="^(en|ta|hi)$")
    patient_id: uuid.UUID | None = None
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)
    tz_offset_minutes: int = Field(default=0, ge=-840, le=840)


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: str | None = None
    head_doctor_name: str | None = None


class AdmissionCreate(BaseModel):
    patient_id: uuid.UUID
    department_id: uuid.UUID | None = None
    attending_doctor_id: uuid.UUID | None = None
    ward_bed: str | None = None
    admission_reason: str = Field(min_length=3)


class DischargeRequest(BaseModel):
    discharge_summary: str = Field(min_length=5)


class EducationArticleCreate(BaseModel):
    slug: str = Field(min_length=3, max_length=128)
    category: str = Field(min_length=2, max_length=64)
    title_en: str = Field(min_length=3, max_length=255)
    title_ta: str = Field(min_length=3, max_length=255)
    summary_en: str = Field(min_length=5)
    summary_ta: str = Field(min_length=5)
    content_en: str = Field(min_length=10)
    content_ta: str = Field(min_length=10)
    source_citation: str = Field(min_length=3, max_length=255)
    is_published: bool = True


class DoctorAvailabilityUpdate(BaseModel):
    availability_schedule: dict[str, Any]
    teleconsultation_enabled: bool = True

