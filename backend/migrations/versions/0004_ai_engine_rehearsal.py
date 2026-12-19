"""AI engine settings, patient AI choice and daily routines.

Idempotent on purpose: revision 0001 builds the schema from the live ORM metadata, so on a brand-new database
these tables may already exist by the time this revision runs.

Revision ID: 0004_ai_engine_rehearsal
Revises: 0003_care_loop
Create Date: 2026-12-19
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.database.session import Base
import app.models  # noqa: F401

revision: str = "0004_ai_engine_rehearsal"
down_revision: Union[str, None] = "0003_care_loop"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

NEW_TABLES = ["ai_engine_settings", "ai_provider_keys", "ai_call_logs", "patient_ai_choices", "patient_routines"]
PATIENT_TABLES = ["patient_ai_choices", "patient_routines"]


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, tables=[Base.metadata.tables[n] for n in NEW_TABLES], checkfirst=True)

    if bind.dialect.name == "postgresql":
        # Same defence-in-depth policy as the other patient-level tables in revision 0001
        for table in PATIENT_TABLES:
            bind.execute(sa.text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;"))
            bind.execute(sa.text(f"DROP POLICY IF EXISTS {table}_isolation ON {table};"))
            bind.execute(sa.text(f"""
                CREATE POLICY {table}_isolation ON {table}
                USING (
                    (
                        current_setting('app.current_user_role', true) = 'patient'
                        AND patient_id IN (SELECT id FROM patients WHERE user_id::text = current_setting('app.current_user_id', true))
                    )
                    OR (
                        current_setting('app.current_user_role', true) = 'doctor'
                        AND patient_id IN (
                            SELECT r.patient_id FROM doctor_patient_relationships r
                            JOIN doctors d ON d.id = r.doctor_id
                            WHERE d.user_id::text = current_setting('app.current_user_id', true)
                              AND r.status = 'active'
                        )
                    )
                );
            """))


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind, tables=[Base.metadata.tables[n] for n in reversed(NEW_TABLES)], checkfirst=True)
