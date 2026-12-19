"""MediBridge modules: symptom tracker, disease prevention library, medication adherence, follow-up metadata.

Idempotent on purpose: revision 0001 builds the schema from the live ORM metadata, so on a brand-new
database these tables/columns may already exist by the time this revision runs.

Revision ID: 0002_inomed_features
Revises: 0001_initial_schema
Create Date: 2026-12-10
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.database.session import Base
import app.models  # noqa: F401

revision: str = "0002_inomed_features"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW_TABLES = ["symptom_logs", "disease_prevention_guides", "medication_dose_logs"]

NEW_COLUMNS = {
    "appointments": [
        sa.Column("priority", sa.String(16), nullable=False, server_default="routine"),
        sa.Column("meeting_provider", sa.String(32), nullable=True),
    ],
    "prescription_items": [
        sa.Column("purpose", sa.String(255), nullable=True),
        sa.Column("food_timing", sa.String(32), nullable=True),
        sa.Column("timing_slots", sa.JSON(), nullable=True),
        sa.Column("side_effects", sa.Text(), nullable=True),
        sa.Column("precautions", sa.Text(), nullable=True),
    ],
}


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    for table, columns in NEW_COLUMNS.items():
        existing = {c["name"] for c in inspector.get_columns(table)}
        for col in columns:
            if col.name not in existing:
                op.add_column(table, col)

    tables = [Base.metadata.tables[name] for name in NEW_TABLES]
    Base.metadata.create_all(bind=bind, tables=tables, checkfirst=True)


def downgrade() -> None:
    bind = op.get_bind()
    tables = [Base.metadata.tables[name] for name in reversed(NEW_TABLES)]
    Base.metadata.drop_all(bind=bind, tables=tables, checkfirst=True)
    for table, columns in NEW_COLUMNS.items():
        for col in columns:
            op.drop_column(table, col.name)
