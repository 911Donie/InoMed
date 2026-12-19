"""Choose-a-doctor care requests (patient asks, doctor accepts with an in-person first visit or declines).

Idempotent like 0002: revision 0001 builds the schema from live ORM metadata, so the table may already exist.

Revision ID: 0003_care_requests
Revises: 0002_inomed_features
Create Date: 2026-12-18
"""
from typing import Sequence, Union

from alembic import op

from app.database.session import Base
import app.models  # noqa: F401

revision: str = "0003_care_requests"
down_revision: Union[str, None] = "0002_inomed_features"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind(), tables=[Base.metadata.tables["care_requests"]], checkfirst=True)


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind(), tables=[Base.metadata.tables["care_requests"]], checkfirst=True)
