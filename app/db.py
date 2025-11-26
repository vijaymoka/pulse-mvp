# app/db.py
import sqlite3
from pathlib import Path
from typing import Optional, Dict, Any
from datetime import datetime

# pulse.db will be created in the project root folder
DB_PATH = Path(__file__).resolve().parent.parent / "pulse.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS pulse_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            source TEXT NOT NULL,
            phone TEXT,
            raw_text TEXT NOT NULL,
            topic TEXT NOT NULL,
            sentiment TEXT NOT NULL,
            emotion TEXT NOT NULL,
            intensity INTEGER NOT NULL,
            location_text TEXT,
            meta TEXT
        );
        """
    )
    conn.commit()
    conn.close()


def insert_pulse_event(
    source: str,
    phone: Optional[str],
    raw_text: str,
    topic: str,
    sentiment: str,
    emotion: str,
    intensity: int,
    location_text: Optional[str] = None,
    meta: Optional[Dict[str, Any]] = None,
):
    conn = get_connection()
    cur = conn.cursor()
    created_at = datetime.utcnow().isoformat()

    cur.execute(
        """
        INSERT INTO pulse_events (
            created_at, source, phone, raw_text,
            topic, sentiment, emotion, intensity,
            location_text, meta
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            created_at,
            source,
            phone,
            raw_text,
            topic,
            sentiment,
            emotion,
            intensity,
            location_text,
            str(meta) if meta is not None else None,
        ),
    )
    conn.commit()
    conn.close()


def get_topic_stats():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT topic,
               sentiment,
               COUNT(*) as count
        FROM pulse_events
        GROUP BY topic, sentiment
        ORDER BY count DESC
        """
    )
    rows = cur.fetchall()
    conn.close()
    return [dict(r) for r in rows]
