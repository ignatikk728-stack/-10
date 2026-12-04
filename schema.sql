PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS monitoring_sessions (
    id INTEGER PRIMARY KEY,
    started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    ended_at TEXT,
    medium_threshold INTEGER NOT NULL CHECK (medium_threshold BETWEEN 1 AND 99),
    high_threshold INTEGER NOT NULL CHECK (
        high_threshold BETWEEN 2 AND 100 AND high_threshold > medium_threshold
    ),
    CHECK (ended_at IS NULL OR ended_at >= started_at)
);

CREATE TABLE IF NOT EXISTS measurements (
    id INTEGER PRIMARY KEY,
    session_id INTEGER NOT NULL REFERENCES monitoring_sessions(id),
    measured_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    noise_percent INTEGER NOT NULL CHECK (noise_percent BETWEEN 0 AND 100)
);

CREATE INDEX IF NOT EXISTS measurements_session_time
    ON measurements(session_id, measured_at, id);

CREATE VIEW IF NOT EXISTS measurement_history AS
SELECT m.id, m.session_id, m.measured_at, m.noise_percent,
       CASE
           WHEN m.noise_percent >= s.high_threshold THEN 'high'
           WHEN m.noise_percent >= s.medium_threshold THEN 'medium'
           ELSE 'low'
       END AS noise_level
FROM measurements AS m
JOIN monitoring_sessions AS s ON s.id = m.session_id;
