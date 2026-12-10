import sqlite3
from pathlib import Path


ROOT = Path(__file__).resolve().parent


SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS monitoring_sessions (
    id INTEGER PRIMARY KEY,
    started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    ended_at TEXT,
    medium_threshold INTEGER NOT NULL CHECK (medium_threshold BETWEEN 1 AND 99),
    high_threshold INTEGER NOT NULL CHECK (
        high_threshold BETWEEN 2 AND 100 AND high_threshold > medium_threshold
    ),
    low_threshold INTEGER NOT NULL DEFAULT 0 CHECK (
        low_threshold >= 0 AND low_threshold < medium_threshold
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
           WHEN m.noise_percent >= s.low_threshold THEN 'low'
           ELSE 'below_low'
       END AS noise_level
FROM measurements AS m
JOIN monitoring_sessions AS s ON s.id = m.session_id;
"""


def connect(path=ROOT / "noise.sqlite3.db"):
    connection = sqlite3.connect(path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        columns = connection.execute("PRAGMA table_info(monitoring_sessions)").fetchall()
        if columns and "low_threshold" not in {column[1] for column in columns}:
            connection.executescript(
                """BEGIN IMMEDIATE;
                ALTER TABLE monitoring_sessions ADD COLUMN low_threshold
                    INTEGER NOT NULL DEFAULT 0
                    CHECK (low_threshold >= 0 AND low_threshold < medium_threshold);
                DROP VIEW IF EXISTS measurement_history;
                """ + SCHEMA + "COMMIT;"
            )
        else:
            connection.executescript(SCHEMA)
    except Exception:
        connection.close()
        raise
    return connection


def start_session(connection, medium, high, *, low=0):
    with connection:
        cursor = connection.execute(
            """INSERT INTO monitoring_sessions (low_threshold, medium_threshold, high_threshold)
               VALUES (?, ?, ?)""",
            (low, medium, high),
        )
    return cursor.lastrowid


def finish_session(connection, session_id):
    with connection:
        connection.execute(
            """UPDATE monitoring_sessions
               SET ended_at = strftime('%Y-%m-%dT%H:%M:%fZ', 'now')
               WHERE id = ? AND ended_at IS NULL""",
            (session_id,),
        )


def record_measurement(connection, session_id, percent):
    with connection:
        cursor = connection.execute(
            "INSERT INTO measurements (session_id, noise_percent) VALUES (?, ?)",
            (session_id, percent),
        )
        return connection.execute(
            "SELECT noise_level FROM measurement_history WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()[0]


def recent_measurements(connection):
    return connection.execute(
        """SELECT session_id, measured_at, noise_percent, noise_level
           FROM measurement_history
           ORDER BY measured_at DESC, id DESC LIMIT 20"""
    ).fetchall()
