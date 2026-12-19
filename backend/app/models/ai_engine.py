from datetime import datetime
import uuid

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base
from app.models.user import utcnow


class AIEngineSettings(Base):
    """One row (id 1). No active provider means the built-in rules do all the work."""

    __tablename__ = "ai_engine_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    active_provider: Mapped[str | None] = mapped_column(String(16), nullable=True)
    daily_limit: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    features: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)  # feature -> bool, missing means on
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AIProviderKey(Base):
    """Key and model per provider. The key is encrypted and is never sent back to a browser."""

    __tablename__ = "ai_provider_keys"

    provider: Mapped[str] = mapped_column(String(16), primary_key=True)  # anthropic | openai | gemini
    encrypted_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    key_hint: Mapped[str | None] = mapped_column(String(8), nullable=True)
    model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    test_result: Mapped[str | None] = mapped_column(String(16), nullable=True)  # ok, or an AIError code
    tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AICallLog(Base):
    """Cost and reliability only. Never holds the question, the answer or which patient it was about."""

    __tablename__ = "ai_call_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    provider: Mapped[str] = mapped_column(String(16), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    feature: Mapped[str] = mapped_column(String(16), nullable=False)
    result: Mapped[str] = mapped_column(String(16), nullable=False)  # ok, or an AIError code
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class PatientAIChoice(Base):
    """A patient's own yes or no to using an outside AI service. No row means no."""

    __tablename__ = "patient_ai_choices"

    patient_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("patients.id", ondelete="CASCADE"), primary_key=True)
    allowed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
