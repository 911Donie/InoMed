"""Join the two lines of development that both started at 0002: care requests and scheduling, and Care Loop and AI engine.

Revision ID: 0005_join_care_loop
Revises: 0004_scheduling_reports, 0004_ai_engine_rehearsal
Create Date: 2026-12-19
"""
from typing import Sequence, Union

revision: str = "0005_join_care_loop"
down_revision: Union[str, Sequence[str], None] = ("0004_scheduling_reports", "0004_ai_engine_rehearsal")
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
