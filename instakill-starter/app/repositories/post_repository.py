"""SQLite repository for posts used by search and moderation."""
import sqlite3

from app.db.database import get_connection


class PostRepository:
    """Reads post records without exposing SQLite details to search logic."""

    def list_searchable_posts(self) -> list[dict]:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT id AS post_id, user_id, content FROM post ORDER BY id ASC"
            ).fetchall()
        return [
            {
                "post_id": int(row["post_id"]),
                "user_id": int(row["user_id"]),
                "content": str(row["content"]),
            }
            for row in rows
        ]

    def create(self, user_id: int, content: str, spam_status: str = "unchecked") -> dict:
        with get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO post (user_id, content, spam_status) VALUES (?, ?, ?)",
                (user_id, content, spam_status),
            )
            post_id = int(cursor.lastrowid)
            row = conn.execute(
                "SELECT id, user_id, content, spam_status, created_at "
                "FROM post WHERE id = ?", (post_id,)
            ).fetchone()
        return self._post(row)

    def update_content(self, post_id: int, content: str, spam_status: str) -> dict | None:
        with get_connection() as conn:
            cursor = conn.execute(
                "UPDATE post SET content = ?, spam_status = ? WHERE id = ?",
                (content, spam_status, post_id),
            )
            if cursor.rowcount == 0:
                return None
            row = conn.execute(
                "SELECT id, user_id, content, spam_status, created_at "
                "FROM post WHERE id = ?", (post_id,)
            ).fetchone()
        return self._post(row)

    def get(self, post_id: int) -> dict | None:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT id, user_id, content, spam_status, created_at "
                "FROM post WHERE id = ?", (post_id,)
            ).fetchone()
        return self._post(row) if row is not None else None

    def user_exists(self, user_id: int) -> bool:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM user WHERE id = ?", (user_id,)
            ).fetchone()
        return row is not None

    @staticmethod
    def _post(row: sqlite3.Row) -> dict:
        return {
            "id": int(row["id"]),
            "user_id": int(row["user_id"]),
            "content": str(row["content"]),
            "spam_status": str(row["spam_status"]),
            "created_at": str(row["created_at"]),
        }