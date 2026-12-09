from typing import Any
import uuid

from sqlalchemy.orm import Session

from app.models.audit import AuditLog

_SENSITIVE_KEYS = {"password", "password_hash", "token", "access_token", "refresh_token", "secret", "mfa_secret"}


def _sanitise_metadata(metadata: dict[str, Any] | None) -> dict[str, Any] | None:
    if not metadata:
        return None
    cleaned: dict[str, Any] = {}
    for k, v in metadata.items():
        if any(s in k.lower() for s in _SENSITIVE_KEYS):
            cleaned[k] = "[REDACTED]"
        elif isinstance(v, dict):
            cleaned[k] = _sanitise_metadata(v)
        else:
            cleaned[k] = v
    return cleaned


def log_audit_event(
    db: Session,
    *,
    actor_user_id: uuid.UUID | None,
    actor_role: str,
    event_type: str,
    resource_type: str,
    action: str,
    outcome: str = "success",
    patient_id: uuid.UUID | None = None,
    resource_id: str | uuid.UUID | None = None,
    ip_address: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    """Creates an append-only audit log entry without storing secrets or raw clinical content."""
    entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_role=actor_role,
        patient_id=patient_id,
        event_type=event_type,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        action=action,
        outcome=outcome,
        ip_address=ip_address,
        metadata_json=_sanitise_metadata(metadata),
    )
    db.add(entry)
    return entry

