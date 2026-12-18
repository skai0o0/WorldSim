"""Counter branches, ordered commands and per-observer evidence."""

from alembic import op

revision = "0002_scene"
down_revision = "0001_chat"


def upgrade():
    op.execute("""
        CREATE TABLE scenes (
            id uuid PRIMARY KEY,
            owner text NOT NULL,
            actor text NOT NULL CHECK (actor='resident_02'),
            revision bigint NOT NULL DEFAULT 0,
            state jsonb NOT NULL,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp()
        );
        CREATE INDEX owner_scenes ON scenes (owner, created_at DESC);
        CREATE TABLE scene_turns (
            scene_id uuid NOT NULL REFERENCES scenes(id),
            id uuid NOT NULL,
            base_revision bigint NOT NULL,
            command text NOT NULL,
            plan jsonb NOT NULL,
            cursor integer NOT NULL DEFAULT 0,
            status text NOT NULL CHECK (status IN ('running','completed','blocked','clarify','interrupted')),
            reason text,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            PRIMARY KEY (scene_id,id)
        );
        CREATE UNIQUE INDEX one_scene_writer ON scene_turns(scene_id) WHERE status='running';
        CREATE TABLE scene_steps (
            scene_id uuid NOT NULL,
            turn_id uuid NOT NULL,
            step_index integer NOT NULL,
            revision bigint NOT NULL,
            elapsed integer NOT NULL,
            PRIMARY KEY (scene_id,revision),
            UNIQUE (scene_id,turn_id,step_index),
            FOREIGN KEY (scene_id,turn_id) REFERENCES scene_turns(scene_id,id)
        );
        CREATE TABLE scene_observations (
            scene_id uuid NOT NULL REFERENCES scenes(id),
            revision bigint NOT NULL,
            ordinal integer NOT NULL,
            viewer text NOT NULL,
            evidence jsonb NOT NULL,
            PRIMARY KEY (scene_id, viewer, revision, ordinal)
        );
    """)


def downgrade():
    op.execute("DROP TABLE scene_observations, scene_steps, scene_turns, scenes")
