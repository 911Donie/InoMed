"""The only door to an outside AI service.

Every AI feature calls ask(). It checks, in this order: an admin has turned an engine on, the feature is on, the
patient has said yes, and the limits are not used up. If any check fails, or the AI fails, the caller gets None and
uses the built-in rules. So the app does the same jobs with no key, no internet or a vendor outage.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import re
import time
from typing import Generic, TypeVar

from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.ai import providers
from app.ai.providers import PROVIDERS, AIError, Photo
from app.core.config import get_settings
from app.models.ai_engine import AICallLog, AIEngineSettings, AIProviderKey, PatientAIChoice
from app.models.organization import Patient
from app.models.user import User
from app.security.crypto import decrypt_text

T = TypeVar("T", bound=BaseModel)

FEATURES = ("rehearsal", "listening", "photo", "assistant", "reports")
LABELS = {"anthropic": "Anthropic Claude", "openai": "OpenAI", "gemini": "Google Gemini"}
PER_USER_HOURLY_LIMIT = 60


@dataclass
class Outcome(Generic[T]):
    value: T | None
    engine: str | None = None  # label of the engine that answered
    why: str | None = None  # off | feature_off | not_allowed | limit | an AIError code


def _now() -> datetime:
    return datetime.now(timezone.utc)


def engine_settings(db: Session) -> AIEngineSettings:
    """The saved row, or the defaults when an admin has not touched the page yet (not added to the session)."""
    return db.get(AIEngineSettings, 1) or AIEngineSettings(id=1, active_provider=None, daily_limit=500, features={})


def feature_on(row: AIEngineSettings, feature: str) -> bool:
    return bool((row.features or {}).get(feature, True))


def read_key(row: AIProviderKey | None, provider: str) -> tuple[str | None, str]:
    """(key, where it came from): saved | server | unreadable | none"""
    if row and row.encrypted_key:
        try:
            return decrypt_text(row.encrypted_key), "saved"
        except ValueError:
            return None, "unreadable"  # the encryption key changed since it was saved
    from_env = getattr(get_settings(), f"{provider.upper()}_API_KEY")
    return (from_env, "server") if from_env else (None, "none")


def connect(provider: str, key: str):
    return PROVIDERS[provider](key)


def model_of(row: AIProviderKey | None, provider: str) -> str:
    return (row.model if row else None) or PROVIDERS[provider].default_model


def patient_allows(db: Session, patient: Patient) -> bool:
    choice = db.get(PatientAIChoice, patient.id)
    return bool(choice and choice.allowed)


def calls_today(db: Session) -> int:
    start = _now().replace(hour=0, minute=0, second=0, microsecond=0)
    return db.query(func.count(AICallLog.id)).filter(AICallLog.created_at >= start).scalar() or 0


_CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\+?\d[\d\s-]{7,}\d")


def remove_identity(text: str, *people: User | None, record_number: str | None = None) -> str:
    """Names, phone numbers, emails and record numbers are taken out before text leaves the server."""
    for person in people:
        for part in (person.full_name if person else "").split():
            if len(part) > 2 and part.upper() != "DEMO":
                text = re.sub(rf"(?<!\w){re.escape(part)}(?!\w)", "[name]", text, flags=re.IGNORECASE)
    if record_number:
        text = text.replace(record_number, "[number]")
    return _CONTACT.sub("[contact]", text)


def ask(
    db: Session, *, feature: str, user: User, system: str, text: str, answer_type: type[T],
    patient: Patient | None = None, photo: Photo | None = None,
) -> Outcome[T]:
    """Adds a usage row to the session; the calling endpoint commits it."""
    settings = engine_settings(db)
    provider = settings.active_provider
    if provider not in PROVIDERS:
        return Outcome(None, why="off")
    if not feature_on(settings, feature):
        return Outcome(None, why="feature_off")
    if patient is not None and not patient_allows(db, patient):
        return Outcome(None, why="not_allowed")
    row = db.get(AIProviderKey, provider)
    key, _ = read_key(row, provider)
    if not key:
        return Outcome(None, why="off")
    mine = db.query(func.count(AICallLog.id)).filter(AICallLog.user_id == user.id, AICallLog.created_at >= _now() - timedelta(hours=1)).scalar() or 0
    if mine >= PER_USER_HOURLY_LIMIT or calls_today(db) >= settings.daily_limit:
        return Outcome(None, why="limit")

    text = remove_identity(text, user, patient.user if patient else None, record_number=patient.medical_record_number if patient else None)
    model = model_of(row, provider)
    log = AICallLog(user_id=user.id, provider=provider, model=model, feature=feature, result="ok")
    began = time.monotonic()
    value: T | None = None
    try:
        value, raw = providers.ask(connect(provider, key), model=model, system=system, text=text, answer_type=answer_type, photo=photo)
        log.input_tokens, log.output_tokens = raw.input_tokens, raw.output_tokens
    except AIError as exc:
        log.result = exc.code
    log.latency_ms = round((time.monotonic() - began) * 1000)
    db.add(log)
    db.flush()
    return Outcome(value, engine=LABELS[provider] if value is not None else None, why=None if value is not None else log.result)
