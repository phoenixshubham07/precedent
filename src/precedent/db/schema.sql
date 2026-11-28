-- Precedent schema. Idempotent: safe to run on every setup.
--
-- Access model: the API connects as `precedent_app`, which has SELECT only and is subject
-- to row-level security. Every request sets `precedent.viewer_role` inside its
-- transaction; rows whose visibility that role may not read do not exist for that
-- request. If the setting is missing, no row is visible (fail closed).

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS meta (
    key   text PRIMARY KEY,
    value text NOT NULL
);

CREATE TABLE IF NOT EXISTS viewer_roles (
    role text PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS access_rules (
    role       text NOT NULL REFERENCES viewer_roles ON DELETE CASCADE,
    visibility text NOT NULL,
    PRIMARY KEY (role, visibility)
);

-- `levels`: the distinct visibility levels of the project's records. Project names and
-- their classification are not secret; their contents are.
CREATE TABLE IF NOT EXISTS projects (
    project_id text PRIMARY KEY,
    name       text NOT NULL,
    levels     text[] NOT NULL
);

CREATE TABLE IF NOT EXISTS people (
    person_id text PRIMARY KEY,
    name      text NOT NULL,
    team      text,
    role      text
);

CREATE TABLE IF NOT EXISTS records (
    record_id  text PRIMARY KEY,
    kind       text NOT NULL CHECK (kind IN ('document', 'message', 'meeting', 'task')),
    project_id text NOT NULL REFERENCES projects,
    ts         timestamp,
    author_id  text NOT NULL,
    visibility text NOT NULL,
    title      text NOT NULL DEFAULT '',
    status     text NOT NULL DEFAULT '',
    supersedes text NOT NULL DEFAULT '',
    channel    text NOT NULL DEFAULT '',
    due_date   timestamp,
    body       text NOT NULL,
    refs       text[] NOT NULL DEFAULT '{}',
    embedding  vector(1024),
    fts        tsvector GENERATED ALWAYS AS (
                   to_tsvector('english', coalesce(title, '') || ' ' || body)
               ) STORED
);
CREATE INDEX IF NOT EXISTS records_project_ts ON records (project_id, ts);
CREATE INDEX IF NOT EXISTS records_fts ON records USING gin (fts);

CREATE TABLE IF NOT EXISTS claims (
    record_id   text PRIMARY KEY REFERENCES records ON DELETE CASCADE,
    project_id  text NOT NULL,
    visibility  text NOT NULL,
    act         text NOT NULL,
    attribute   text,
    value       text,
    previous    text,
    reason      text,
    alternative text,
    confidence  real NOT NULL,
    method      text NOT NULL
);

-- True when the current request's viewer role may read `vis`. Missing role -> false.
CREATE OR REPLACE FUNCTION precedent_visible(vis text) RETURNS boolean
LANGUAGE sql STABLE AS $$
    SELECT EXISTS (
        SELECT 1
        FROM access_rules a
        WHERE a.role = nullif(current_setting('precedent.viewer_role', true), '')
          AND a.visibility = vis
    )
$$;

ALTER TABLE records ENABLE ROW LEVEL SECURITY;
ALTER TABLE records FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS records_by_viewer ON records;
CREATE POLICY records_by_viewer ON records FOR SELECT USING (precedent_visible(visibility));

ALTER TABLE claims ENABLE ROW LEVEL SECURITY;
ALTER TABLE claims FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS claims_by_viewer ON claims;
CREATE POLICY claims_by_viewer ON claims FOR SELECT USING (precedent_visible(visibility));
