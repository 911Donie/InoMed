"""Initial UnifiedCare AI schema and PostgreSQL Row-Level Security policies.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-09
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy import text

from app.database.session import Base
import app.models  # noqa: F401

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)

    if bind.dialect.name == "postgresql":
        # PostgreSQL Row-Level Security defense-in-depth on sensitive clinical tables
        rls_statements = [
            "ALTER TABLE medical_records ENABLE ROW LEVEL SECURITY;",
            """
            CREATE POLICY medical_records_isolation ON medical_records
            USING (
                current_setting('app.current_user_role', true) = 'patient'
                AND patient_id IN (SELECT id FROM patients WHERE user_id::text = current_setting('app.current_user_id', true))
                OR (
                    current_setting('app.current_user_role', true) = 'doctor'
                    AND patient_id IN (
                        SELECT patient_id FROM doctor_patient_relationships r
                        JOIN doctors d ON d.id = r.doctor_id
                        WHERE d.user_id::text = current_setting('app.current_user_id', true)
                          AND r.status = 'active'
                    )
                )
            );
            """,
            "ALTER TABLE prescriptions ENABLE ROW LEVEL SECURITY;",
            """
            CREATE POLICY prescriptions_isolation ON prescriptions
            USING (
                current_setting('app.current_user_role', true) = 'patient'
                AND patient_id IN (SELECT id FROM patients WHERE user_id::text = current_setting('app.current_user_id', true))
                OR (
                    current_setting('app.current_user_role', true) = 'doctor'
                    AND patient_id IN (
                        SELECT patient_id FROM doctor_patient_relationships r
                        JOIN doctors d ON d.id = r.doctor_id
                        WHERE d.user_id::text = current_setting('app.current_user_id', true)
                          AND r.status = 'active'
                    )
                )
            );
            """,
            # Prevent UPDATE/DELETE on append-only audit_logs at DB rule level
            "CREATE OR REPLACE RULE audit_logs_no_update AS ON UPDATE TO audit_logs DO INSTEAD NOTHING;",
            "CREATE OR REPLACE RULE audit_logs_no_delete AS ON DELETE TO audit_logs DO INSTEAD NOTHING;",
        ]
        for stmt in rls_statements:
            bind.execute(text(stmt))


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        bind.execute(text("DROP RULE IF EXISTS audit_logs_no_delete ON audit_logs;"))
        bind.execute(text("DROP RULE IF EXISTS audit_logs_no_update ON audit_logs;"))
        bind.execute(text("DROP POLICY IF EXISTS prescriptions_isolation ON prescriptions;"))
        bind.execute(text("DROP POLICY IF EXISTS medical_records_isolation ON medical_records;"))
    Base.metadata.drop_all(bind=bind)

