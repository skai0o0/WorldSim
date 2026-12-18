"""Persistent conversations and turn inspection."""

from alembic import op

revision = "0001_chat"
down_revision = None


def upgrade():
    op.execute("""
        CREATE TABLE conversations (
            id uuid PRIMARY KEY,
            owner text NOT NULL,
            title text NOT NULL DEFAULT '',
            profile text NOT NULL DEFAULT 'owner_chat',
            revision bigint NOT NULL DEFAULT 0 CHECK (revision >= 0),
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        );
        CREATE INDEX recent_chats ON conversations (owner, updated_at DESC);
        CREATE TABLE turns (
            id uuid PRIMARY KEY,
            conversation_id uuid NOT NULL REFERENCES conversations(id),
            client_turn_id uuid NOT NULL,
            base_revision bigint NOT NULL,
            fingerprint text NOT NULL,
            profile jsonb NOT NULL,
            status text NOT NULL CHECK (status IN
                ('running','completed','cancelled','failed','interrupted')),
            error text,
            retry_of uuid,
            created_at timestamptz NOT NULL DEFAULT now(),
            ended_at timestamptz,
            UNIQUE(conversation_id, client_turn_id),
            UNIQUE(conversation_id, id),
            FOREIGN KEY(conversation_id, retry_of) REFERENCES turns(conversation_id,id)
        );
        CREATE UNIQUE INDEX active_turn ON turns(conversation_id) WHERE status='running';
        CREATE TABLE messages (
            id uuid PRIMARY KEY,
            conversation_id uuid NOT NULL,
            turn_id uuid NOT NULL,
            position bigint NOT NULL,
            role text NOT NULL CHECK (role IN ('assistant','user')),
            content text NOT NULL CHECK (length(content) > 0),
            created_at timestamptz NOT NULL DEFAULT now(),
            FOREIGN KEY(conversation_id,turn_id) REFERENCES turns(conversation_id,id),
            UNIQUE(conversation_id,position),
            UNIQUE(turn_id,role)
        );
        CREATE TABLE turn_stages (
            turn_id uuid NOT NULL REFERENCES turns(id),
            seq smallint NOT NULL CHECK(seq BETWEEN 1 AND 6),
            stage text NOT NULL,
            status text NOT NULL CHECK(status IN ('running','completed','failed','skipped','cancelled','interrupted')),
            details jsonb NOT NULL,
            started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            ended_at timestamptz,
            PRIMARY KEY(turn_id,seq)
        );
    """)


def downgrade():
    op.execute("DROP TABLE turn_stages, messages, turns, conversations")
