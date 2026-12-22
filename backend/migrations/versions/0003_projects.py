"""Milestone 4: DARPAN projects and their progress updates."""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE core.projects
          ADD COLUMN listed_on DATE,  -- when the project was entered on the source site
          -- Amounts too large for the unit the source gives: kept, but left out of totals.
          ADD COLUMN amounts_doubtful BOOLEAN NOT NULL DEFAULT false,
          -- False once the source no longer lists the project. Such rows are not shown.
          ADD COLUMN is_listed BOOLEAN NOT NULL DEFAULT true
    """)
    # One project can have several updates with the same phase and date, so the site's own id is
    # the key, as it is for projects.
    op.execute("DELETE FROM core.project_updates")
    op.execute("""
        ALTER TABLE core.project_updates
          DROP CONSTRAINT
            project_updates_project_code_project_name_district_phase_ap_key,
          ADD COLUMN source_record_id TEXT NOT NULL,
          ADD COLUMN department TEXT,
          ADD UNIQUE (source_id, source_record_id)
    """)
    op.execute("CREATE INDEX ON core.project_updates (project_id)")
    op.execute("CREATE INDEX ON core.project_updates (project_code)")


def downgrade() -> None:
    op.execute("DELETE FROM core.project_updates")
    op.execute("""
        ALTER TABLE core.project_updates DROP COLUMN source_record_id, DROP COLUMN department,
          ADD CONSTRAINT project_updates_project_code_project_name_district_phase_ap_key
          UNIQUE NULLS NOT DISTINCT
            (project_code, project_name, district, phase, approve_date, source_id)
    """)
    op.execute(
        "DROP INDEX core.project_updates_project_id_idx, core.project_updates_project_code_idx"
    )
    op.execute("""
        ALTER TABLE core.projects
          DROP COLUMN listed_on, DROP COLUMN amounts_doubtful, DROP COLUMN is_listed
    """)
