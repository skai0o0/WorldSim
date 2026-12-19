"""Bind each counter scenario to its server-assigned participant."""

from alembic import op

revision = "0008_reunion"
down_revision = "0007_creator_trials"


def upgrade():
    op.execute("""
        ALTER TABLE scenes DROP CONSTRAINT scenes_actor_check,
        ADD CONSTRAINT scenes_actor_check CHECK (
            actor = CASE state->>'variant'
                WHEN 'reunion' THEN 'resident_12'
                WHEN 'teammate' THEN 'resident_15'
                ELSE 'resident_02'
            END
        )
    """)


def downgrade():
    # Refuse the downgrade if a guest still owns a scene. Never relabel a save.
    op.execute("""
        ALTER TABLE scenes DROP CONSTRAINT scenes_actor_check,
        ADD CONSTRAINT scenes_actor_check CHECK (actor='resident_02')
    """)
