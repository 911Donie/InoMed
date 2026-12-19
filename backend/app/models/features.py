"""MediBridge feature models: symptom tracking, doctor-approved disease prevention guides, medication adherence."""
from datetime import date, datetime
import uuid

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base
from app.models.user import utcnow


class SymptomLog(Base):
    """Patient-reported symptom entry with explainable rule-based triage and doctor review workflow."""

    __tablename__ = "symptom_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    symptom: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    severity: Mapped[int] = mapped_column(Integer, nullable=False)  # 0 (none) – 10 (worst imaginable)
    onset_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    triage_level: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # routine | attention | urgent | emergency
    triage_reasons: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    doctors_notified: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    status: Mapped[str] = mapped_column(String(16), default="open", nullable=False, index=True)  # open | acknowledged | resolved
    doctor_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_by_doctor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    __table_args__ = (
        Index("ix_symptom_logs_patient_created", "patient_id", "created_at"),
    )


class DiseasePreventionGuide(Base):
    """Multilingual disease prevention guidance. Visible to patients only after a verified doctor approves it."""

    __tablename__ = "disease_prevention_guides"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # infectious | seasonal | chronic | lifestyle
    # {"en": "...", "ta": "...", "hi": "..."}
    disease_name: Mapped[dict] = mapped_column(JSON, nullable=False)
    summary: Mapped[dict] = mapped_column(JSON, nullable=False)
    # {"en": ["step", ...], "ta": [...], "hi": [...]}
    prevention_steps: Mapped[dict] = mapped_column(JSON, nullable=False)
    warning_signs: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    keywords: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    source_citation: Mapped[str] = mapped_column(String(255), nullable=False)

    status: Mapped[str] = mapped_column(String(16), default="pending_review", nullable=False, index=True)  # pending_review | approved | archived
    author_doctor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True)
    approved_by_doctor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class CareRequest(Base):
    """A patient's request to be taken into a doctor's care.

    The doctor accepts (and must then book the first, in-person visit) or declines. Accepting creates the
    doctor–patient relationship that unlocks the clinical workspace for that patient.
    """

    __tablename__ = "care_requests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    doctor_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("doctors.id", ondelete="CASCADE"), nullable=False, index=True)
    consultation_need: Mapped[str] = mapped_column(Text, nullable=False)
    preliminary_symptoms: Mapped[str | None] = mapped_column(Text, nullable=True)  # as reported by the patient
    observed_symptoms: Mapped[str | None] = mapped_column(Text, nullable=True)  # as observed by the doctor at the first visit

    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False, index=True)  # pending | accepted | declined | cancelled
    doctor_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # First visit is always in person
    first_appointment_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True)
    visit_location: Mapped[str | None] = mapped_column(String(500), nullable=True)
    visit_instructions: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        Index("ix_care_requests_doctor_status", "doctor_id", "status"),
    )


class MedicationDoseLog(Base):
    """One row per dose slot the patient marks as taken or skipped (adherence tracking)."""

    __tablename__ = "medication_dose_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    prescription_item_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("prescription_items.id", ondelete="CASCADE"), nullable=False, index=True)
    dose_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    slot: Mapped[str] = mapped_column(String(16), nullable=False)  # morning | afternoon | evening | night
    status: Mapped[str] = mapped_column(String(16), nullable=False)  # taken | skipped
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    __table_args__ = (
        Index("ix_dose_logs_unique_slot", "prescription_item_id", "dose_date", "slot", unique=True),
    )


class AppointmentRequest(Base):
    """A patient's request for a follow-up visit, or to move a visit the doctor scheduled, at a free slot.

    The doctor accepts (the appointment is created or moved) or declines (a scheduled visit stays as it was).
    """

    __tablename__ = "appointment_requests"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    doctor_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("doctors.id", ondelete="CASCADE"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)  # follow_up | reschedule
    # The visit to move (reschedule) or the visit created on acceptance (follow_up)
    appointment_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("appointments.id", ondelete="SET NULL"), nullable=True)
    requested_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    requested_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    appointment_type: Mapped[str] = mapped_column(String(32), default="in_person", nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False, index=True)  # pending | accepted | declined | cancelled
    doctor_response: Mapped[str | None] = mapped_column(Text, nullable=True)
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    __table_args__ = (
        Index("ix_appt_requests_doctor_status", "doctor_id", "status"),
    )


class DocumentExtraction(Base):
    """Text and lab values read from an uploaded report, cached so it is parsed once."""

    __tablename__ = "document_extractions"

    document_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("medical_documents.id", ondelete="CASCADE"), primary_key=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)  # read | image | no_text | error
    text_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    findings: Mapped[list | None] = mapped_column(JSON, nullable=True)
    parser_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    extracted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
