"""
database.py - SQLite persistence for translation history and user settings.

One file-based database (data/app.db). Tables:
    history   - every translation (id, source_lang, target_lang, source_text, target_text, created_at)
    settings  - per-client theme preference (client_id -> theme)
"""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_FILE = Path(__file__).parent / "data" / "app.db"


def get_conn() -> sqlite3.Connection:
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_lang TEXT NOT NULL,
                target_lang TEXT NOT NULL,
                source_text TEXT NOT NULL,
                target_text TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS settings (
                client_id TEXT PRIMARY KEY,
                theme TEXT NOT NULL DEFAULT 'light'
            )
            """
        )


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


# --- History ---

def add_history(source_lang: str, target_lang: str, source_text: str, target_text: str) -> dict:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO history (source_lang, target_lang, source_text, target_text, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (source_lang, target_lang, source_text, target_text, _iso_now()),
        )
        row = conn.execute("SELECT * FROM history WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)


def list_history(limit: int = 200) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM history ORDER BY created_at DESC, id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


def delete_history(entry_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM history WHERE id = ?", (entry_id,))
        return cur.rowcount > 0


def clear_history() -> int:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM history")
        return cur.rowcount


# --- Settings ---

def get_theme(client_id: str) -> str:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT theme FROM settings WHERE client_id = ?", (client_id,)
        ).fetchone()
        return row["theme"] if row else "light"


def set_theme(client_id: str, theme: str) -> str:
    if theme not in ("light", "dark"):
        raise ValueError("theme must be 'light' or 'dark'")
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO settings (client_id, theme) VALUES (?, ?) "
            "ON CONFLICT(client_id) DO UPDATE SET theme = excluded.theme",
            (client_id, theme),
        )
    return theme


init_db()
