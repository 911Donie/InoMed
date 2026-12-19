from datetime import date, datetime
import uuid

from pydantic import BaseModel, Field, field_validator


class SymptomLogCreate(BaseModel):
    symptom: str = Field(min_length=2, max_length=120)
    severity: int = Field(ge=0, le=10)
    onset_date: date | None = None
    temperature_c: float | None = Field(default=None, ge=30, le=45)
    notes: str | None = Field(default=None, max_length=2000)


class SymptomReview(BaseModel):
    status: str = Field(pattern="^(acknowledged|resolved)$")
    doctor_response: str = Field(min_length=2, max_length=2000)


class LocalisedText(BaseModel):
    en: str = Field(min_length=2)
    ta: str | None = None
    hi: str | None = None


class LocalisedList(BaseModel):
    en: list[str] = Field(min_length=1)
    ta: list[str] | None = None
    hi: list[str] | None = None


class PreventionGuideCreate(BaseModel):
    slug: str = Field(min_length=3, max_length=128, pattern="^[a-z0-9-]+$")
    category: str = Field(pattern="^(infectious|seasonal|chronic|lifestyle)$")
    disease_name: LocalisedText
    summary: LocalisedText
    prevention_steps: LocalisedList
    warning_signs: LocalisedList | None = None
    keywords: list[str] = Field(default_factory=list)
    source_citation: str = Field(min_length=3, max_length=255)


class PreventionGuideReview(BaseModel):
    decision: str = Field(pattern="^(approved|archived|pending_review)$")
    review_notes: str | None = Field(default=None, max_length=1000)


class DoseLogCreate(BaseModel):
    prescription_item_id: uuid.UUID
    slot: str = Field(pattern="^(morning|afternoon|evening|night)$")
    # "pending" clears an earlier tick (the patient un-checked the box)
    status: str = Field(pattern="^(taken|skipped|pending)$")
    dose_date: date | None = None
    # The browser's getTimezoneOffset(), so the course's first day matches the patient's calendar
    tz_offset_minutes: int = Field(default=0, ge=-840, le=840)


class FollowUpCreate(BaseModel):
    patient_id: uuid.UUID
    scheduled_start: datetime
    duration_minutes: int = Field(default=20, ge=10, le=120)
    mode: str = Field(pattern="^(in_person|teleconsultation)$")
    priority: str = Field(default="routine", pattern="^(routine|soon|urgent)$")
    reason: str = Field(min_length=3, max_length=1000)
    meet_link: str | None = Field(default=None, max_length=512)
    symptom_log_id: uuid.UUID | None = None

    @field_validator("meet_link")
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        return v.strip() if v and v.strip() else None


class CareRequestCreate(BaseModel):
    doctor_id: uuid.UUID
    consultation_need: str = Field(min_length=3, max_length=1000)
    preliminary_symptoms: str | None = Field(default=None, max_length=2000)
    # Optional profile details so the doctor sees age and sex on the prescription pad
    date_of_birth: date | None = None
    biological_sex: str | None = Field(default=None, pattern="^(male|female|other|unknown)$")

    @field_validator("date_of_birth")
    @classmethod
    def _dob_in_past(cls, v: date | None) -> date | None:
        if v is not None and (v > date.today() or v.year < 1900):
            raise ValueError("Date of birth must be a real past date.")
        return v


class CareRequestAccept(BaseModel):
    """The first visit is always in person, so accepting requires its time and place."""

    scheduled_start: datetime
    duration_minutes: int = Field(default=30, ge=10, le=180)
    visit_location: str = Field(min_length=3, max_length=500)
    visit_instructions: str | None = Field(default=None, max_length=2000)


class CareRequestDecline(BaseModel):
    reason: str | None = Field(default=None, max_length=1000)


class IntakeUpdate(BaseModel):
    observed_symptoms: str = Field(max_length=4000)


class AppointmentRequestCreate(BaseModel):
    # follow_up: a new visit at a free slot; reschedule: move a scheduled visit to a free slot
    kind: str = Field(pattern="^(follow_up|reschedule)$")
    doctor_id: uuid.UUID | None = None
    appointment_id: uuid.UUID | None = None
    scheduled_start: datetime
    appointment_type: str = Field(default="in_person", pattern="^(in_person|teleconsultation)$")
    reason: str | None = Field(default=None, max_length=1000)
    tz_offset_minutes: int = Field(default=0, ge=-840, le=840)


class AppointmentRequestDecline(BaseModel):
    reason: str | None = Field(default=None, max_length=500)
