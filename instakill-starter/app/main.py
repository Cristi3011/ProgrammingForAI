
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.db.database import init_db
from app.api.feed import router as feed_router
from app.api.search import router as search_router
from app.api.posts import router as posts_router
from app.api.moderation import router as moderation_router
from app.services.feed_service import FeedService
from app.services.search_service import SearchService
from app.spam import (
    ClassifierSpamFilter,
    LLMSpamFilter,
    configured_spam_filter,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    app.state.search_service = SearchService()
    app.state.feed_service = FeedService()
    app.state.spam_filter = configured_spam_filter()
    app.state.llm_spam_filter = LLMSpamFilter()
    app.state.classifier_spam_filter = ClassifierSpamFilter()
    yield


app = FastAPI(title="InstaKill", lifespan=lifespan)

app.include_router(search_router)
app.include_router(feed_router)
app.include_router(posts_router)
app.include_router(moderation_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
