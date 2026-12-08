"""HTTP endpoints for creating and updating posts."""

import logging

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.repositories.post_repository import PostRepository

router = APIRouter()
logger = logging.getLogger(__name__)


class CreatePostRequest(BaseModel):
    user_id: int
    content: str = Field(min_length=1, max_length=500)


class UpdatePostRequest(BaseModel):
    content: str = Field(min_length=1, max_length=500)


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


@router.post("/posts", status_code=201)
def create_post(payload: CreatePostRequest, request: Request) -> dict:
    if not payload.content.strip():
        raise HTTPException(status_code=422, detail="content must not be empty")
    repository = PostRepository()
    if not repository.user_exists(payload.user_id):
        raise HTTPException(status_code=404, detail=f"User {payload.user_id} was not found.")

    spam_status = "unchecked"
    try:
        spam_filter = getattr(request.app.state, "spam_filter", None)
        if spam_filter is not None:
            spam_status = _status_for(spam_filter.check(payload.content.strip()))
    except Exception:
        logger.exception("Spam filter failed while creating post")
        spam_status = "unchecked"

    return repository.create(payload.user_id, payload.content.strip(), spam_status)


@router.patch("/posts/{post_id}")
def update_post(post_id: int, payload: UpdatePostRequest, request: Request) -> dict:
    if not payload.content.strip():
        raise HTTPException(status_code=422, detail="content must not be empty")
    repository = PostRepository()
    if repository.get(post_id) is None:
        raise HTTPException(status_code=404, detail=f"Post {post_id} was not found.")

    spam_status = "unchecked"
    try:
        spam_filter = getattr(request.app.state, "spam_filter", None)
        if spam_filter is not None:
            spam_status = _status_for(spam_filter.check(payload.content.strip()))
    except Exception:
        logger.exception("Spam filter failed while updating post")
        spam_status = "unchecked"

    return repository.update_content(
        post_id, payload.content.strip(), spam_status
    )
