from datetime import datetime
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base
from app.models.enums import ConsentStatus, RelationshipStatus
from app.models.user import utcnow


class DoctorPatientRelationship(Base):
    __tablename__ = "doctor_patient_relationships"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    doctor_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("doctors.id", ondelete="CASCADE"), nullable=False, index=True)
    patient_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    hospital_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True)
    relationship_type: Mapped[str] = mapped_column(String(64), default="primary_care", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=RelationshipStatus.ACTIVE.value, nullable=False, index=True)
    can_view_records: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    can_create_records: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    delegated_from_doctor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        Index("ix_doc_pat_rel_active", "doctor_id", "patient_id", "status"),
    )


class ConsentRecord(Base):
    __tablename__ = "consent_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    granted_to_doctor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("doctors.id", ondelete="CASCADE"), nullable=True, index=True)
    granted_to_hospital_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("hospitals.id", ondelete="CASCADE"), nullable=True, index=True)
    scope: Mapped[str] = mapped_column(String(128), default="full_ehr_read_and_care", nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=ConsentStatus.GRANTED.value, nullable=False, index=True)
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

