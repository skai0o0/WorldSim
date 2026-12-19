"""Persistent participant sessions separate from autonomous previews."""

from alembic import op

revision = "0009_play"
down_revision = "0008_reunion"


def upgrade():
    op.execute("""
        CREATE TABLE play_sessions (
          id uuid PRIMARY KEY,
          owner text NOT NULL REFERENCES browser_sessions(owner),
          actor text NOT NULL,
          spec jsonb NOT NULL,
          state jsonb NOT NULL,
          revision bigint NOT NULL DEFAULT 0,
          updated_at timestamptz NOT NULL DEFAULT clock_timestamp()
        );
        CREATE INDEX player_saves ON play_sessions(owner,updated_at DESC);
        CREATE TABLE play_commands (
          session_id uuid NOT NULL REFERENCES play_sessions(id),
          id uuid NOT NULL, request jsonb NOT NULL, plan jsonb NOT NULL,
          cursor integer NOT NULL DEFAULT 0,
          status text NOT NULL DEFAULT 'running', reason text,
          created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
          PRIMARY KEY(session_id,id)
        );
        CREATE UNIQUE INDEX play_one_writer ON play_commands(session_id) WHERE status='running';
        CREATE TABLE play_log (
          session_id uuid NOT NULL, command_id uuid NOT NULL,
          revision bigint NOT NULL, trace jsonb NOT NULL,
          PRIMARY KEY(session_id,revision),
          FOREIGN KEY(session_id,command_id) REFERENCES play_commands(session_id,id)
        );
        CREATE TABLE play_memories (
          session_id uuid NOT NULL REFERENCES play_sessions(id),
          revision bigint NOT NULL, ordinal integer NOT NULL,
          viewer text NOT NULL, audience text[] NOT NULL, event jsonb NOT NULL,
          PRIMARY KEY(session_id,viewer,revision,ordinal)
        )
    """)


def downgrade():
    op.execute("DROP TABLE play_memories, play_log, play_commands, play_sessions")
