from datetime import date, datetime
import uuid

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base
from app.models.user import utcnow


class TeachBackSession(Base):
    """No longer used: say-it-back was removed. The table stays so that answers patients already gave are not deleted."""

    __tablename__ = "teach_back_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    prescription_item_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("prescription_items.id", ondelete="CASCADE"), nullable=False, index=True)
    requested_by_doctor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="in_progress", nullable=False, index=True)  # requested | in_progress | completed
    said_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    results: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # topic -> {status, attempts, first_said, via}
    first_try_percent: Mapped[int | None] = mapped_column(Integer, nullable=True)
    final_percent: Mapped[int | None] = mapped_column(Integer, nullable=True)
    needs_attention: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RemedyLog(Base):
    """No longer used: the home remedies list was removed. The table stays so that what patients saved is not deleted."""

    __tablename__ = "remedy_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    patient_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("patients.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    remedy_key: Mapped[str | None] = mapped_column(String(40), nullable=True)
    how_taken: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)  # active | stopped
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    stopped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CommunityDailyCount(Base):
    """Aggregated counts only: no names, no record numbers, no links to patients."""

    __tablename__ = "community_daily_counts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    day: Mapped[date] = mapped_column(Date, nullable=False)
    district: Mapped[str] = mapped_column(String(100), nullable=False)
    syndrome: Mapped[str] = mapped_column(String(32), nullable=False)
    count: Mapped[int] = mapped_column(Integer, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    __table_args__ = (Index("ix_community_counts_cell", "day", "district", "syndrome", unique=True),)


class CommunityAdvisory(Base):
    """A doctor-approved notice for one district, always tied to a doctor-approved prevention guide."""

    __tablename__ = "community_advisories"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    district: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    syndrome: Mapped[str] = mapped_column(String(32), nullable=False)
    guide_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("disease_prevention_guides.id", ondelete="CASCADE"), nullable=False)
    published_by_doctor_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("doctors.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PatientRoutine(Base):
    """What an ordinary day looks like for a patient. A prescription is rehearsed against it before it is signed."""

    __tablename__ = "patient_routines"

    patient_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("patients.id", ondelete="CASCADE"), primary_key=True)
    day: Mapped[dict] = mapped_column(JSON, nullable=False)  # see app.care.rehearsal.Routine
    recorded_by: Mapped[str] = mapped_column(String(16), default="patient", nullable=False)  # patient | doctor
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
