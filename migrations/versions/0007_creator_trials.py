"""Tie a creator exercise to its browser owner, start time and single new world."""

from alembic import op

revision = "0007_creator_trials"
down_revision = "0006_encounters"


def upgrade():
    op.execute("""
        CREATE TABLE creator_trials (
            id uuid PRIMARY KEY,
            owner text NOT NULL REFERENCES browser_sessions(owner),
            started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            world_id uuid UNIQUE REFERENCES worlds(id)
        )
    """)


def downgrade():
    op.execute("DROP TABLE creator_trials")
