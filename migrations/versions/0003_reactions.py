"""Record reaction decisions and their outcomes alongside the triggering steps."""

from alembic import op

revision = "0003_reactions"
down_revision = "0002_scene"


def upgrade():
    op.execute(
        "ALTER TABLE scene_steps ADD COLUMN reactions jsonb NOT NULL DEFAULT '[]'::jsonb"
    )


def downgrade():
    op.execute("ALTER TABLE scene_steps DROP COLUMN reactions")
