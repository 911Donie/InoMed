"""Appointment requests (follow-up / reschedule at a free 30-minute slot) and cached report text.

Idempotent like 0002/0003: revision 0001 builds the schema from live ORM metadata, so the tables may already exist.

Revision ID: 0004_scheduling_reports
Revises: 0003_care_requests
Create Date: 2026-12-19
"""
from typing import Sequence, Union

from alembic import op

from app.database.session import Base
import app.models  # noqa: F401

revision: str = "0004_scheduling_reports"
down_revision: Union[str, None] = "0003_care_requests"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("appointment_requests", "document_extractions")


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind(), tables=[Base.metadata.tables[t] for t in TABLES], checkfirst=True)


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind(), tables=[Base.metadata.tables[t] for t in reversed(TABLES)], checkfirst=True)
