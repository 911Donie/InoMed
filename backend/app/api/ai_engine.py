"""Choosing the AI engine (admin) and choosing whether to be part of it (patient).

A saved key goes in and never comes out: responses carry only its last four characters.
"""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.ai import providers, service
from app.ai.providers import PROVIDERS, AIError
from app.api.features import _own_patient
from app.database.session import get_db
from app.models.ai_engine import AICallLog, AIEngineSettings, AIProviderKey, PatientAIChoice
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.ai_engine import EngineUpdate, MyAIChoice, ProviderUpdate
from app.security.crypto import encrypt_text
from app.security.permissions import get_client_ip, get_current_user, require_roles
from app.services.audit import log_audit_event

router = APIRouter(tags=["AI engine"])
admin_only = require_roles(UserRole.ADMIN)


def _audit(db: Session, request: Request, user: User, action: str, resource_id: str, *, patient_id=None, **metadata) -> None:
    log_audit_event(
        db, actor_user_id=user.id, actor_role=user.role, patient_id=patient_id, event_type="ai_engine", resource_type="ai_engine",
        resource_id=resource_id, action=action, outcome="success", ip_address=get_client_ip(request), metadata=metadata or None,
    )


def _known(provider: str) -> str:
    if provider not in PROVIDERS:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown AI provider.")
    return provider


def _provider_row(db: Session, provider: str) -> AIProviderKey:
    row = db.get(AIProviderKey, provider)
    if row is None:
        row = AIProviderKey(provider=provider)
        db.add(row)
    return row


def _view(db: Session) -> dict:
    settings = service.engine_settings(db)
    cards = []
    for provider, cls in PROVIDERS.items():
        row = db.get(AIProviderKey, provider)
        key, source = service.read_key(row, provider)
        cards.append({
            "id": provider,
            "label": service.LABELS[provider],
            "key_source": source,
            "key_hint": row.key_hint if row and source == "saved" else key[-4:] if key else None,
            "model": service.model_of(row, provider),
            "default_model": cls.default_model,
            "test_result": row.test_result if row else None,
            "tested_at": row.tested_at.isoformat() if row and row.tested_at else None,
        })
    ok = case((AICallLog.result == "ok", 1), else_=0)
    usage = (
        db.query(
            AICallLog.provider, AICallLog.feature, func.count(AICallLog.id), func.sum(ok), func.sum(AICallLog.input_tokens),
            func.sum(AICallLog.output_tokens), func.avg(AICallLog.latency_ms),
        )
        .filter(AICallLog.created_at >= service._now() - timedelta(days=7))
        .group_by(AICallLog.provider, AICallLog.feature)
        .order_by(AICallLog.provider, AICallLog.feature)
        .all()
    )
    return {
        "active_provider": settings.active_provider,
        "daily_limit": settings.daily_limit,
        "calls_today": service.calls_today(db),
        "features": {f: service.feature_on(settings, f) for f in service.FEATURES},
        "providers": cards,
        "usage": [
            {"provider": p, "feature": f, "calls": n, "failed": n - int(good), "input_tokens": int(i), "output_tokens": int(o), "average_ms": round(ms)}
            for p, f, n, good, i, o, ms in usage
        ],
    }


@router.get("/admin/ai")
def get_engine(user: User = Depends(admin_only), db: Session = Depends(get_db)):
    return _view(db)


@router.put("/admin/ai")
def choose_engine(payload: EngineUpdate, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    settings = db.get(AIEngineSettings, 1)
    if settings is None:
        settings = AIEngineSettings(id=1)
        db.add(settings)
    chosen = payload.active_provider
    if chosen and chosen != settings.active_provider:
        row = db.get(AIProviderKey, chosen)
        if not service.read_key(row, chosen)[0] or row is None or row.test_result != "ok":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Save a key and run the test successfully before you turn this engine on.")
    before = settings.active_provider
    settings.active_provider, settings.daily_limit, settings.features, settings.updated_by_user_id = chosen, payload.daily_limit, payload.features, user.id
    _audit(db, request, user, "update_engine", "settings", before=before, after=chosen, daily_limit=payload.daily_limit, features=payload.features)
    db.commit()
    return _view(db)


@router.put("/admin/ai/providers/{provider}")
def save_provider(provider: str, payload: ProviderUpdate, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    row = _provider_row(db, _known(provider))
    if payload.api_key:
        row.encrypted_key, row.key_hint = encrypt_text(payload.api_key), payload.api_key[-4:]
    if payload.model:
        row.model = payload.model
    row.test_result, row.tested_at = None, None  # a new key or model has to be tested again
    _audit(db, request, user, "update_provider", provider, key_changed=bool(payload.api_key), model=row.model)
    db.commit()
    return _view(db)


@router.delete("/admin/ai/providers/{provider}/key")
def remove_key(provider: str, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    row = _provider_row(db, _known(provider))
    row.encrypted_key = row.key_hint = row.test_result = row.tested_at = None
    settings = db.get(AIEngineSettings, 1)
    if settings and settings.active_provider == provider:
        settings.active_provider = None
    _audit(db, request, user, "remove_key", provider)
    db.commit()
    return _view(db)


class _Ping(BaseModel):
    ready: bool


@router.post("/admin/ai/providers/{provider}/test")
def test_provider(provider: str, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    """One tiny real request with invented text, to prove that the key and the model work together."""
    row = db.get(AIProviderKey, _known(provider))
    key, _ = service.read_key(row, provider)
    if not key:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Save a key first.")
    try:
        providers.ask(
            service.connect(provider, key), model=service.model_of(row, provider),
            system="This is a connection test.", text="Answer with ready set to true.", answer_type=_Ping,
        )
        result = "ok"
    except AIError as exc:
        result = exc.code
    row = _provider_row(db, provider)
    row.test_result, row.tested_at = result, service._now()
    _audit(db, request, user, "test_provider", provider, result=result)
    db.commit()
    return _view(db)


@router.get("/admin/ai/providers/{provider}/models")
def provider_models(provider: str, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    """The models this key can really use, straight from the provider."""
    key, _ = service.read_key(db.get(AIProviderKey, _known(provider)), provider)
    if not key:
        return {"models": [], "error": "no_key"}
    try:
        return {"models": providers.list_models(service.connect(provider, key)), "error": None}
    except AIError as exc:
        return {"models": [], "error": exc.code}


@router.get("/ai/status")
def ai_status(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """What the signed-in person may know: which engine is on, and their own choice."""
    settings = service.engine_settings(db)
    provider = settings.active_provider
    on = bool(provider) and bool(service.read_key(db.get(AIProviderKey, provider), provider)[0])
    out = {"engine": service.LABELS[provider] if on else None, "features": {f: on and service.feature_on(settings, f) for f in service.FEATURES}, "my_choice": None}
    if user.role == UserRole.PATIENT.value:
        out["my_choice"] = service.patient_allows(db, _own_patient(db, user))
    return out


@router.put("/ai/my-choice")
def set_my_choice(payload: MyAIChoice, request: Request, user: User = Depends(require_roles(UserRole.PATIENT)), db: Session = Depends(get_db)):
    patient = _own_patient(db, user)
    choice = db.get(PatientAIChoice, patient.id)
    if choice is None:
        choice = PatientAIChoice(patient_id=patient.id)
        db.add(choice)
    choice.allowed = payload.allowed
    _audit(db, request, user, "allow_ai" if payload.allowed else "refuse_ai", "patient_choice", patient_id=patient.id)
    db.commit()
    return ai_status(user, db)
