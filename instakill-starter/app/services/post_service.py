"""Shared post creation operation for the HTTP API and MCP tools."""

import logging

from fastapi import HTTPException

from app.repositories.post_repository import PostRepository

logger = logging.getLogger(__name__)


def _status_for(verdict) -> str:
    if verdict is None:
        return "unchecked"
    if isinstance(verdict, dict):
        is_spam = verdict.get("is_spam")
    else:
        is_spam = getattr(verdict, "is_spam", None)
    if is_spam is None:
        return "unchecked"
    return "spam" if is_spam else "ok"


def create_post_for_user(
    user_id: int,
    content: str,
    spam_filter=None,
    repository: PostRepository | None = None,
) -> dict:
    """Moderate and save a post for the specified user."""
    content = content.strip()
    if not content:
        raise HTTPException(status_code=422, detail="content must not be empty")

    repository = repository or PostRepository()
    if not repository.user_exists(user_id):
        raise HTTPException(status_code=404, detail=f"User {user_id} was not found.")

    spam_status = "unchecked"
    try:
        if spam_filter is not None:
            spam_status = _status_for(spam_filter.check(content))
    except Exception:
        logger.exception("Spam filter failed while creating post")
        spam_status = "unchecked"

    return repository.create(user_id, content, spam_status)
