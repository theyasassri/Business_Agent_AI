"""Create promise_events table with Row-Level Security (RLS).

Revision ID: 0003_promise_events
Revises: 0002_auth_refresh_tokens
Create Date: 2027-01-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_promise_events"
down_revision: str | Sequence[str] | None = "0002_auth_refresh_tokens"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_UID_EXPR = "NULLIF(current_setting('app.current_user_id', true), '')::uuid"


def upgrade() -> None:
    op.create_table(
        "promise_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "promise_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("promises.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("event_type", sa.Text(), nullable=False),
        sa.Column("from_status", sa.Text(), nullable=True),
        sa.Column("to_status", sa.Text(), nullable=True),
        sa.Column("actor", sa.Text(), nullable=False, server_default="user"),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=True),
        sa.Column("at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_promise_events_user_id", "promise_events", ["user_id"])
    op.create_index("ix_promise_events_promise_id", "promise_events", ["promise_id"])

    op.execute("ALTER TABLE promise_events ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE promise_events FORCE ROW LEVEL SECURITY")
    op.execute(
        f"""
        CREATE POLICY promise_events_isolation_policy ON promise_events
        USING (user_id = {_UID_EXPR})
        WITH CHECK (user_id = {_UID_EXPR})
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON promise_events TO cos_app")


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS promise_events_isolation_policy ON promise_events")
    op.drop_table("promise_events")
