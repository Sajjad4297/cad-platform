CREATE TABLE IF NOT EXISTS pipeline.jobs (
 id text PRIMARY KEY, filename text NOT NULL, format text NOT NULL,
 target text NOT NULL, state text NOT NULL, created timestamptz DEFAULT now(),
 error text, bytes bigint NOT NULL, face_count integer, units text
);
CREATE INDEX IF NOT EXISTS queue ON pipeline.jobs(state,created);
CREATE TABLE IF NOT EXISTS geometry.faces (
 job_id text NOT NULL REFERENCES pipeline.jobs ON DELETE CASCADE,
 ordinal integer NOT NULL, boundary geometry(Polygon,0) NOT NULL,
 PRIMARY KEY(job_id,ordinal)
);
CREATE INDEX IF NOT EXISTS boundaries ON geometry.faces USING gist(boundary);

CREATE TABLE IF NOT EXISTS pipeline.estimates (
 job_id text PRIMARY KEY REFERENCES pipeline.jobs ON DELETE CASCADE,
 sources jsonb NOT NULL,
 items jsonb NOT NULL DEFAULT '[]',
 revision integer NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS pipeline.recognition (
 job_id text PRIMARY KEY REFERENCES pipeline.jobs ON DELETE CASCADE,
 report jsonb NOT NULL, revision integer NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS pipeline.recognition_history (
 job_id text NOT NULL REFERENCES pipeline.jobs ON DELETE CASCADE,
 revision integer NOT NULL, report jsonb NOT NULL,
 archived_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(job_id,revision)
);
