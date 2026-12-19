"""Participant exchanges pinned to a world projection, outside its journal."""

from alembic import op

revision = "0006_encounters"
down_revision = "0005_sessions"


def upgrade():
    op.execute("""
        CREATE TABLE encounters (
            id uuid PRIMARY KEY,
            world_id uuid NOT NULL REFERENCES worlds(id),
            owner text NOT NULL REFERENCES browser_sessions(owner),
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            origin jsonb NOT NULL,
            frame jsonb NOT NULL,
            state jsonb NOT NULL,
            revision integer NOT NULL DEFAULT 0 CHECK (revision >= 0)
        );
        CREATE INDEX encounter_owner ON encounters(owner, world_id, created_at);
        CREATE TABLE encounter_turns (
            encounter_id uuid NOT NULL REFERENCES encounters(id),
            id uuid NOT NULL,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            base_revision integer NOT NULL,
            command text NOT NULL,
            plan jsonb NOT NULL,
            cursor integer NOT NULL DEFAULT 0,
            status text NOT NULL CHECK (status IN ('running','completed','blocked','interrupted')),
            reason text,
            steps jsonb NOT NULL DEFAULT '[]'::jsonb,
            PRIMARY KEY(encounter_id, id)
        );
        CREATE UNIQUE INDEX encounter_running ON encounter_turns(encounter_id)
            WHERE status='running';
    """)


def downgrade():
    op.execute("DROP TABLE encounter_turns, encounters")
