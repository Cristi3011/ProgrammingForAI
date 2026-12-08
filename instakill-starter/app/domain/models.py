"""Domain schema: User and Post. Pydantic models mirroring the SQL DDL in app/db/database.py."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class User(BaseModel):
    id: int | None = None
    username: str
    created_at: datetime | None = None


class Post(BaseModel):
    id: int | None = None
    user_id: int
    content: str
    spam_status: Literal["ok", "spam", "unchecked"] = "unchecked"
    created_at: datetime | None = None


class SpamVerdict(BaseModel):
    is_spam: bool
    category: Literal["none", "scam", "promotion", "engagement_bait"]
    reason: str = Field(max_length=300)


class RewriteProposal(BaseModel):
    rewritten_text: str = Field(min_length=1, max_length=500)
    style: Literal["pun", "sarcasm", "absurd"]
