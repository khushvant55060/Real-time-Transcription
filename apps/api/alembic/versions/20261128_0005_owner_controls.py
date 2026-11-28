"""Owner role, session source, product switches, audit log, and rate buckets."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261128_0005"
down_revision: str | None = "20261127_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_owner", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column("users", sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "sessions",
        sa.Column("source", sa.String(length=16), server_default="recording", nullable=False),
    )
    op.execute(
        """
        UPDATE sessions
        SET source = 'pasted'
        WHERE engine IS NULL
          AND status = 'completed'
          AND COALESCE(duration_ms, 0) = 0
        """
    )
    op.create_check_constraint("ck_sessions_source", "sessions", "source IN ('recording', 'pasted')")
    op.create_index("ix_usage_events_user_created", "usage_events", ["user_id", "created_at"])
    op.create_table(
        "app_controls",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("signup_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "transcription_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column(
            "read_aloud_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("emergency_lock", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "turnstile_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("daily_cost_usd", sa.Numeric(12, 2), nullable=False),
        sa.Column("daily_stt_seconds", sa.Integer(), nullable=False),
        sa.Column("daily_tts_chars", sa.Integer(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("id = 1", name="ck_app_controls_singleton"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "audit_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("actor_email", sa.Text(), nullable=True),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("target_type", sa.String(length=40), nullable=True),
        sa.Column("target_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("ip", sa.Text(), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("detail", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_events_created", "audit_events", ["created_at"])
    op.create_table(
        "rate_buckets",
        sa.Column("bucket", sa.Text(), nullable=False),
        sa.Column("hits", sa.Integer(), nullable=False),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("bucket"),
    )


def downgrade() -> None:
    op.drop_table("rate_buckets")
    op.drop_index("ix_audit_events_created", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_table("app_controls")
    op.drop_index("ix_usage_events_user_created", table_name="usage_events")
    op.drop_constraint("ck_sessions_source", "sessions", type_="check")
    op.drop_column("sessions", "source")
    op.drop_column("users", "last_seen_at")
    op.drop_column("users", "suspended_at")
    op.drop_column("users", "is_owner")
