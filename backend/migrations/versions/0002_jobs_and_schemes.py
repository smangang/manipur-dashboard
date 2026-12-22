"""Milestone 2: public review notes on schemes, and the scheme link monitor."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE core.schemes ADD COLUMN review_note TEXT")
    op.execute("""
        CREATE TABLE ops.link_status (
          url TEXT PRIMARY KEY,
          source_id TEXT NOT NULL,
          last_checked_at TIMESTAMPTZ NOT NULL,
          http_status INT,
          content_sha256 TEXT,     -- of the last successful read
          changed_at TIMESTAMPTZ   -- when the content last differed from the read before it
        )
    """)


def downgrade() -> None:
    op.execute("DROP TABLE ops.link_status")
    op.execute("ALTER TABLE core.schemes DROP COLUMN review_note")
