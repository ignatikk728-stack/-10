import sqlite3
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def connect(path=ROOT / "noise.sqlite3"):
    connection = sqlite3.connect(path)
    try:
        connection.executescript((ROOT / "schema.sql").read_text(encoding="utf-8"))
    except Exception:
        connection.close()
        raise
    return connection


def start_session(connection, medium, high):
    with connection:
        cursor = connection.execute(
            "INSERT INTO monitoring_sessions (medium_threshold, high_threshold) VALUES (?, ?)",
            (medium, high),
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
