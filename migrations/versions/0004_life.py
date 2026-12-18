"""Immutable creator packages, explicit runs and replay checkpoints."""

from alembic import op

revision = "0004_life"
down_revision = "0003_reactions"


def upgrade():
    op.execute("""
        CREATE TABLE worlds (
            id uuid PRIMARY KEY,
            owner text NOT NULL,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            parent uuid REFERENCES worlds(id),
            parent_revision integer,
            CHECK ((parent IS NULL) = (parent_revision IS NULL)),
            package jsonb NOT NULL,
            version text NOT NULL,
            engine text NOT NULL,
            revision integer NOT NULL DEFAULT 0 CHECK (revision BETWEEN 0 AND 30)
        );
        CREATE INDEX owner_worlds ON worlds(owner, created_at DESC);
        CREATE TABLE world_runs (
            world_id uuid NOT NULL REFERENCES worlds(id),
            id uuid NOT NULL,
            base_revision integer NOT NULL,
            days integer NOT NULL CHECK (days BETWEEN 1 AND 30),
            elapsed_ms integer NOT NULL,
            PRIMARY KEY(world_id,id),
            UNIQUE(world_id,base_revision)
        );
        CREATE TABLE world_days (
            world_id uuid NOT NULL REFERENCES worlds(id),
            day integer NOT NULL CHECK (day BETWEEN 0 AND 30),
            run_id uuid,
            CHECK ((day=0) = (run_id IS NULL)),
            snapshot jsonb NOT NULL,
            events jsonb NOT NULL,
            state_hash text NOT NULL,
            journal_hash text NOT NULL,
            PRIMARY KEY(world_id,day),
            FOREIGN KEY(world_id,run_id) REFERENCES world_runs(world_id,id)
        );
    """)


def downgrade():
    op.execute("DROP TABLE world_days, world_runs, worlds")
