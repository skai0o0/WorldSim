"""Register existing local browser owners without copying cookie material."""

from alembic import op

revision = "0005_sessions"
down_revision = "0004_life"


def upgrade():
    op.execute("""
        CREATE TABLE browser_sessions (
            owner text PRIMARY KEY,
            created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
            revoked_at timestamptz
        );
        INSERT INTO browser_sessions(owner)
        SELECT owner FROM conversations
        UNION SELECT owner FROM scenes
        UNION SELECT owner FROM worlds;
    """)


def downgrade():
    op.execute("DROP TABLE browser_sessions")
