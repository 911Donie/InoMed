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
    status: str = Field(pattern="^(taken|skipped)$")
    dose_date: date | None = None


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
