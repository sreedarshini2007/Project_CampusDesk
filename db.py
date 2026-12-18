import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator


PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_DATABASE_PATH = PROJECT_ROOT / "campus_desk.db"
DATABASE_SCHEMA = """
CREATE TABLE IF NOT EXISTS chat_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_key TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(session_id) REFERENCES chat_sessions(id)
);

CREATE TABLE IF NOT EXISTS complaints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Open',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def _database_path(db_path: str | Path | None = None) -> Path:
    if db_path is not None:
        return Path(db_path)
    configured_path = os.getenv("CAMPUS_DESK_DB_PATH")
    return Path(configured_path) if configured_path else DEFAULT_DATABASE_PATH


def _clean_text(value: object, field_name: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field_name} must be text.")
    value = value.strip()
    if not value:
        raise ValueError(f"{field_name} cannot be blank.")
    return value


@contextmanager
def _connection(
    db_path: str | Path | None = None,
) -> Generator[sqlite3.Connection, None, None]:
    path = _database_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        with connection:
            connection.executescript(DATABASE_SCHEMA)
            yield connection
    finally:
        connection.close()


def initialize_database(db_path: str | Path | None = None) -> None:
    """Create the SRS tables if they do not already exist."""
    with _connection(db_path):
        pass


def _get_or_create_session_id(
    connection: sqlite3.Connection, session_key: str
) -> int:
    connection.execute(
        "INSERT INTO chat_sessions (session_key) VALUES (?) "
        "ON CONFLICT(session_key) DO NOTHING",
        (session_key,),
    )
    row = connection.execute(
        "SELECT id FROM chat_sessions WHERE session_key = ?",
        (session_key,),
    ).fetchone()
    if row is None:
        raise sqlite3.DatabaseError("The chat session could not be created.")
    return int(row["id"])


def create_chat_session(
    session_key: str, db_path: str | Path | None = None
) -> int:
    session_key = _clean_text(session_key, "Chat session key")
    with _connection(db_path) as connection:
        return _get_or_create_session_id(connection, session_key)


def save_chat_message(
    session_key: str,
    role: str,
    content: str,
    db_path: str | Path | None = None,
) -> int:
    session_key = _clean_text(session_key, "Chat session key")
    content = _clean_text(content, "Message content")
    role = _clean_text(role, "Message role")
    if role not in {"user", "assistant"}:
        raise ValueError("Message role must be 'user' or 'assistant'.")

    with _connection(db_path) as connection:
        session_id = _get_or_create_session_id(connection, session_key)
        cursor = connection.execute(
            "INSERT INTO chat_messages (session_id, role, content) "
            "VALUES (?, ?, ?)",
            (session_id, role, content),
        )
        return int(cursor.lastrowid)


def get_chat_messages(
    session_key: str, db_path: str | Path | None = None
) -> list[dict[str, object]]:
    session_key = _clean_text(session_key, "Chat session key")
    with _connection(db_path) as connection:
        rows = connection.execute(
            """
            SELECT chat_messages.id, chat_messages.role, chat_messages.content,
                   chat_messages.created_at
            FROM chat_messages
            JOIN chat_sessions ON chat_sessions.id = chat_messages.session_id
            WHERE chat_sessions.session_key = ?
            ORDER BY chat_messages.id
            """,
            (session_key,),
        ).fetchall()
    return [dict(row) for row in rows]


def list_chat_sessions(
    db_path: str | Path | None = None,
) -> list[dict[str, object]]:
    with _connection(db_path) as connection:
        rows = connection.execute(
            """
            SELECT chat_sessions.session_key, chat_sessions.created_at,
                   (SELECT content
                    FROM chat_messages
                    WHERE chat_messages.session_id = chat_sessions.id
                    ORDER BY chat_messages.id DESC
                    LIMIT 1) AS last_message
            FROM chat_sessions
            ORDER BY chat_sessions.id DESC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def create_complaint(
    category: str,
    description: str,
    db_path: str | Path | None = None,
) -> dict[str, object]:
    category = _clean_text(category, "Complaint category")
    description = _clean_text(description, "Complaint description")
    with _connection(db_path) as connection:
        cursor = connection.execute(
            "INSERT INTO complaints (category, description) VALUES (?, ?)",
            (category, description),
        )
        row = connection.execute(
            "SELECT id, category, description, status, created_at "
            "FROM complaints WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
    if row is None:
        raise sqlite3.DatabaseError("The complaint could not be retrieved.")
    return dict(row)
