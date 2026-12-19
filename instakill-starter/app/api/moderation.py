"""Endpoints for rewriting and moderation."""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from app.services.funnyfy_service import funnyfy_text
from app.services.moderation_service import check_moderation

router = APIRouter()


class FunnyfyRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)


@router.post("/funnyfy")
def funnyfy(payload: FunnyfyRequest, request: Request) -> dict:
    text = payload.text
    if not text.strip():
        raise HTTPException(status_code=422, detail="text must not be empty")
    return funnyfy_text(text, getattr(request.app.state, "llm_sender", None))


@router.post("/moderation/check")
def moderation_check(payload: dict, request: Request) -> dict:
    if not isinstance(payload, dict):
        raise HTTPException(status_code=422, detail="text is required")
    text = payload.get("text")
    if not isinstance(text, str) or not 1 <= len(text) <= 500:
        raise HTTPException(status_code=422, detail="text must contain 1 to 500 characters")

    return check_moderation(
        text,
        getattr(request.app.state, "llm_spam_filter", None),
        getattr(request.app.state, "classifier_spam_filter", None),
    )
