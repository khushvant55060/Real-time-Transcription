"""Add the session search vector and the library text indexes.

The application does not write search_vector. Triggers rebuild it from the
title, notes, and phrase text.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261127_0002"
down_revision: str | None = "20261127_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.add_column(
        "sessions",
        sa.Column("search_vector", postgresql.TSVECTOR(), nullable=True),
    )
    op.execute("CREATE INDEX ix_sessions_search ON sessions USING gin (search_vector)")
    op.execute(
        "CREATE INDEX ix_segments_original_trgm ON transcript_segments "
        "USING gin (original_text gin_trgm_ops)"
    )
    op.execute(
        "CREATE INDEX ix_segments_edited_trgm ON transcript_segments "
        "USING gin (edited_text gin_trgm_ops)"
    )
    op.create_index("ix_tags_user_id", "tags", ["user_id"])
    op.create_index("ix_session_tags_tag_id", "session_tags", ["tag_id"])
    op.execute(_REFRESH_FUNCTION)
    op.execute(_SESSION_TRIGGER_FUNCTION)
    op.execute(_SEGMENT_TRIGGER_FUNCTION)
    op.execute(
        """
        CREATE TRIGGER sessions_search_after
        AFTER INSERT OR UPDATE OF title, notes ON sessions
        FOR EACH ROW EXECUTE FUNCTION sessions_search_trigger()
        """
    )
    op.execute(
        """
        CREATE TRIGGER segments_search_after
        AFTER INSERT OR UPDATE OR DELETE ON transcript_segments
        FOR EACH ROW EXECUTE FUNCTION segments_search_trigger()
        """
    )
    op.execute("SELECT refresh_session_search(id) FROM sessions")


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS segments_search_after ON transcript_segments")
    op.execute("DROP TRIGGER IF EXISTS sessions_search_after ON sessions")
    op.execute("DROP FUNCTION IF EXISTS segments_search_trigger()")
    op.execute("DROP FUNCTION IF EXISTS sessions_search_trigger()")
    op.execute("DROP FUNCTION IF EXISTS refresh_session_search(uuid)")
    op.drop_index("ix_session_tags_tag_id", table_name="session_tags")
    op.drop_index("ix_tags_user_id", table_name="tags")
    op.execute("DROP INDEX IF EXISTS ix_segments_edited_trgm")
    op.execute("DROP INDEX IF EXISTS ix_segments_original_trgm")
    op.execute("DROP INDEX IF EXISTS ix_sessions_search")
    op.drop_column("sessions", "search_vector")


_REFRESH_FUNCTION = """
CREATE FUNCTION refresh_session_search(target uuid)
RETURNS void
LANGUAGE plpgsql
AS $$
BEGIN
  UPDATE sessions AS s
  SET search_vector = to_tsvector(
    'simple',
    coalesce(s.title, '') || ' ' || coalesce(s.notes, '') || ' ' || coalesce((
      SELECT string_agg(
        coalesce(seg.original_text, '') || ' ' || coalesce(seg.edited_text, ''),
        ' '
      )
      FROM transcript_segments AS seg
      WHERE seg.session_id = target
    ), '')
  )
  WHERE s.id = target;
END;
$$;
"""

_SESSION_TRIGGER_FUNCTION = """
CREATE FUNCTION sessions_search_trigger()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  PERFORM refresh_session_search(NEW.id);
  RETURN NEW;
END;
$$;
"""

_SEGMENT_TRIGGER_FUNCTION = """
CREATE FUNCTION segments_search_trigger()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    PERFORM refresh_session_search(OLD.session_id);
    RETURN OLD;
  END IF;
  PERFORM refresh_session_search(NEW.session_id);
  RETURN NEW;
END;
$$;
"""
