import os
import sqlite3
from pathlib import Path
from typing import Optional


DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "incidents.db"
DATABASE_PATH = Path(os.getenv("INCIDENT_DB_PATH", str(DEFAULT_DB_PATH)))


def get_connection() -> sqlite3.Connection:
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS incidents (
                incident_id TEXT PRIMARY KEY,
                employee_name TEXT NOT NULL,
                employee_id TEXT,
                employee_email TEXT NOT NULL,
                description TEXT NOT NULL,
                priority TEXT NOT NULL,
                status TEXT NOT NULL,
                asset_id TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(incidents)")
        }
        if "employee_id" not in columns:
            connection.execute("ALTER TABLE incidents ADD COLUMN employee_id TEXT")


def create_incident(record: dict) -> dict:
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO incidents (
                incident_id, employee_name, employee_id, employee_email, description,
                priority, status, asset_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["incident_id"],
                record["employee_name"],
                record["employee_id"],
                record["employee_email"],
                record["description"],
                record["priority"],
                record["status"],
                record["asset_id"],
                record["created_at"],
            ),
        )
        return record


def list_incidents() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM incidents ORDER BY created_at DESC"
        ).fetchall()
    return [dict(row) for row in rows]


def get_incident(incident_id: str) -> Optional[dict]:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)
        ).fetchone()
    return dict(row) if row else None


def update_incident_status(incident_id: str, status: str) -> Optional[dict]:
    with get_connection() as connection:
        cursor = connection.execute(
            "UPDATE incidents SET status = ? WHERE incident_id = ?",
            (status, incident_id),
        )
        if cursor.rowcount == 0:
            return None
        row = connection.execute(
            "SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)
        ).fetchone()
    return dict(row) if row else None
