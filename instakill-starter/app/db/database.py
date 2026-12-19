"""SQLite bootstrap for InstaKill. Uses the stdlib sqlite3 module (see R11)."""
import os
import sqlite3
from pathlib import Path

DB_PATH = Path(
    os.environ.get(
        "INSTAKILL_DB_PATH",
        str(Path(__file__).resolve().parent.parent.parent / "instakill.db"),
    )
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS user (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS post (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES user(id),
    content TEXT NOT NULL,
    spam_status TEXT NOT NULL DEFAULT 'unchecked'
        CHECK (spam_status IN ('ok', 'spam', 'unchecked')),
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS follow (
    follower_id INTEGER NOT NULL REFERENCES user(id),
    followed_id INTEGER NOT NULL REFERENCES user(id),
    PRIMARY KEY (follower_id, followed_id),
    CHECK (follower_id != followed_id)
);

CREATE TABLE IF NOT EXISTS "like" (
    user_id INTEGER NOT NULL REFERENCES user(id),
    post_id INTEGER NOT NULL REFERENCES post(id),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, post_id)
);
"""


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_connection() as conn:
        conn.executescript(SCHEMA)
        columns = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(post)").fetchall()
        }
        if "spam_status" not in columns:
            conn.execute(
                "ALTER TABLE post ADD COLUMN spam_status TEXT NOT NULL DEFAULT 'unchecked'"
            )


if __name__ == "__main__":
    init_db()
    print(f"Initialized database at {DB_PATH}")
