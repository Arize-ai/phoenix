-- migrate:up
CREATE TABLE sessions (
  thread_id text PRIMARY KEY,
  agent_session_id text NOT NULL UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now()
);

-- migrate:down
DROP TABLE sessions;
