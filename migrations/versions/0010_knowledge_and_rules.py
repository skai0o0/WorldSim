"""Per-resident episodic knowledge, consolidated beliefs, and session age verification."""

from alembic import op

revision = "0010_knowledge_and_rules"
down_revision = "0009_play"


def upgrade():
    op.execute("""
        ALTER TABLE worlds DROP CONSTRAINT IF EXISTS worlds_revision_check;
        ALTER TABLE worlds ADD CONSTRAINT worlds_revision_check CHECK (revision BETWEEN 0 AND 90);
        ALTER TABLE world_runs DROP CONSTRAINT IF EXISTS world_runs_days_check;
        ALTER TABLE world_runs ADD CONSTRAINT world_runs_days_check CHECK (days BETWEEN 1 AND 90);
        ALTER TABLE world_days DROP CONSTRAINT IF EXISTS world_days_day_check;
        ALTER TABLE world_days ADD CONSTRAINT world_days_day_check CHECK (day BETWEEN 0 AND 90);

        ALTER TABLE browser_sessions ADD COLUMN IF NOT EXISTS age_verified_at timestamptz;

        CREATE TABLE play_episodes (
          session_id uuid NOT NULL REFERENCES play_sessions(id) ON DELETE CASCADE,
          owner text NOT NULL,
          episode_id bigint NOT NULL,
          revision bigint NOT NULL,
          day integer NOT NULL,
          at_minute integer NOT NULL,
          salience integer NOT NULL DEFAULT 50,
          privacy_scope text NOT NULL,
          allowed_audience text[] NOT NULL,
          actors text[] NOT NULL,
          place text,
          topic_tags text[] NOT NULL DEFAULT '{}',
          source_kind text NOT NULL,
          immediate_speaker text,
          original_source text,
          polarity text NOT NULL DEFAULT 'fact',
          digits text[] NOT NULL DEFAULT '{}',
          summary text NOT NULL,
          PRIMARY KEY (session_id, owner, episode_id)
        );
        CREATE INDEX play_episodes_lookup
          ON play_episodes(session_id, owner, day DESC, salience DESC, episode_id DESC);
        CREATE INDEX play_episodes_tags
          ON play_episodes USING GIN (topic_tags);
        CREATE INDEX play_episodes_actors
          ON play_episodes USING GIN (actors);

        CREATE TABLE play_beliefs (
          session_id uuid NOT NULL REFERENCES play_sessions(id) ON DELETE CASCADE,
          owner text NOT NULL,
          belief_key text NOT NULL,
          subject text NOT NULL,
          kind text NOT NULL,
          polarity text NOT NULL DEFAULT 'open',
          confidence integer NOT NULL DEFAULT 70,
          immediate_speaker text,
          original_source text,
          updated_at integer NOT NULL,
          day integer NOT NULL,
          payload jsonb NOT NULL,
          PRIMARY KEY (session_id, owner, belief_key)
        );
    """)


def downgrade():
    op.execute("""
        DROP TABLE IF EXISTS play_beliefs;
        DROP TABLE IF EXISTS play_episodes;
        ALTER TABLE browser_sessions DROP COLUMN IF EXISTS age_verified_at;
        ALTER TABLE world_days DROP CONSTRAINT IF EXISTS world_days_day_check;
        ALTER TABLE world_days ADD CONSTRAINT world_days_day_check CHECK (day BETWEEN 0 AND 30);
        ALTER TABLE world_runs DROP CONSTRAINT IF EXISTS world_runs_days_check;
        ALTER TABLE world_runs ADD CONSTRAINT world_runs_days_check CHECK (days BETWEEN 1 AND 30);
        ALTER TABLE worlds DROP CONSTRAINT IF EXISTS worlds_revision_check;
        ALTER TABLE worlds ADD CONSTRAINT worlds_revision_check CHECK (revision BETWEEN 0 AND 30);
    """)
