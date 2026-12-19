import sqlite3

import pytest
from fastapi import HTTPException
from mcp import Client

from app.db import database
from app.mcp_server import create_mcp_server
from app.repositories.post_repository import PostRepository
from app.services.post_service import create_post_for_user


class FakeSearchService:
    def search(self, query, limit):
        return {"query": query, "results": [{"post_id": 1}]}


class FakeFeedService:
    def get_feed(self, user_id, limit, strategy):
        return {"user_id": user_id, "limit": limit, "strategy": strategy, "posts": []}


class FakeSpamFilter:
    def check(self, text):
        return {"is_spam": False}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_mcp_lists_exact_tools_and_hints():
    server = create_mcp_server(
        42,
        search_service=FakeSearchService(),
        feed_service=FakeFeedService(),
        funnyfy=lambda text: {"rewritten": text},
        moderation=lambda text: {
            "llm": {"verdict": {"is_spam": False}, "latency_ms": 1},
            "classifier": {"verdict": {"is_spam": False}, "latency_ms": 1},
        },
        post_creator=lambda user_id, content: {"user_id": user_id, "content": content},
    )

    async with Client(server) as client:
        tools = await client.list_tools()

    expected = {
        "search_posts": True,
        "get_feed": True,
        "funnyfy": True,
        "check_spam": True,
        "create_post": False,
    }
    assert {tool.name: tool.annotations.read_only_hint for tool in tools.tools} == expected
    assert all("user_id" not in tool.input_schema["properties"] for tool in tools.tools)


@pytest.mark.anyio
async def test_create_post_saves_for_demo_user(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "mcp-post.db")
    database.init_db()
    with sqlite3.connect(database.DB_PATH) as conn:
        conn.execute("INSERT INTO user (id, username) VALUES (42, 'demo')")

    server = create_mcp_server(
        42,
        search_service=FakeSearchService(),
        feed_service=FakeFeedService(),
        funnyfy=lambda text: {"rewritten": text},
        moderation=lambda text: {},
        post_creator=lambda user_id, content: create_post_for_user(
            user_id,
            content,
            FakeSpamFilter(),
            repository=PostRepository(),
        ),
    )

    async with Client(server) as client:
        result = await client.call_tool(
            "create_post", {"content": "A post saved by the demo account"}
        )

    assert result.is_error is False
    with sqlite3.connect(database.DB_PATH) as conn:
        saved = conn.execute(
            "SELECT user_id, content, spam_status FROM post"
        ).fetchone()
    assert saved == (42, "A post saved by the demo account", "ok")


@pytest.mark.anyio
async def test_funnyfy_unavailable_returns_clean_tool_error():
    def unavailable(text):
        raise HTTPException(status_code=503, detail="LLM server is unreachable")

    server = create_mcp_server(
        42,
        search_service=FakeSearchService(),
        feed_service=FakeFeedService(),
        funnyfy=unavailable,
        moderation=lambda text: {},
        post_creator=lambda user_id, content: {},
    )

    async with Client(server) as client:
        result = await client.call_tool("funnyfy", {"text": "A test post"})

    assert result.is_error is True
    error_text = result.content[0].text
    assert "LLM server is unreachable" in error_text
    assert "Traceback" not in error_text
