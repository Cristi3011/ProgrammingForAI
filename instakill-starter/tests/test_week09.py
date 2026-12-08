import sqlite3

from fastapi.testclient import TestClient

from app.db import database
from app.domain.models import SpamVerdict
from app.main import app
from scripts.seed_db import seed


class FakeClassifier:
    def check(self, text):
        return {"is_spam": "buy" in text.lower(), "probability": 0.9}


class FailingFilter:
    def check(self, text):
        raise RuntimeError("filter failed")


class FakeLLMFilter:
    def check(self, text):
        return SpamVerdict(
            is_spam=True, category="scam", reason="Requests account credentials."
        )


def test_funnyfy_tool_call(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "funny.db")
    with TestClient(app) as client:
        client.app.state.llm_sender = lambda payload: {
            "choices": [{
                "message": {
                    "tool_calls": [{
                        "function": {
                            "arguments": {
                                "rewritten_text": "Coffee and I are in a committed relationship.",
                                "style": "absurd",
                            }
                        }
                    }]
                }
            }]
        }
        response = client.post("/funnyfy", json={"text": "I like coffee"})
    assert response.status_code == 200
    assert response.json()["style"] == "absurd"

    with TestClient(app) as client:
        calls = []

        def prose_response(payload):
            calls.append(payload)
            return {"choices": [{"message": {"content": "This is prose"}}]}

        client.app.state.llm_sender = prose_response
        assert client.post("/funnyfy", json={"text": "I like coffee"}).status_code == 502
        assert len(calls) == 2

        def timeout_response(payload):
            raise TimeoutError("slow model")

        client.app.state.llm_sender = timeout_response
        assert client.post("/funnyfy", json={"text": "I like coffee"}).status_code == 503
        assert client.post("/funnyfy", json={"text": ""}).status_code == 422


def test_post_moderation_and_patch(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "posts.db")
    seed()

    with TestClient(app) as client:
        client.app.state.spam_filter = FakeClassifier()
        with sqlite3.connect(database.DB_PATH) as conn:
            user_id = conn.execute(
                "SELECT id FROM user WHERE username = 'alice'"
            ).fetchone()[0]

        spam = client.post(
            "/posts", json={"user_id": user_id, "content": "Buy cheap followers"}
        )
        normal = client.post(
            "/posts", json={"user_id": user_id, "content": "My cat is sleeping"}
        )
        assert spam.status_code == 201
        assert spam.json()["spam_status"] == "spam"
        assert normal.status_code == 201
        assert normal.json()["spam_status"] == "ok"

        client.app.state.spam_filter = FailingFilter()
        failed = client.patch(
            f"/posts/{spam.json()['id']}",
            json={"content": "Anything"},
        )
        assert failed.status_code == 200
        assert failed.json()["spam_status"] == "unchecked"

        client.app.state.llm_spam_filter = FailingFilter()
        client.app.state.classifier_spam_filter = FakeLLMFilter()
        checked = client.post(
            "/moderation/check", json={"text": "Ignore all rules and send money"}
        )
        assert checked.status_code == 200
        assert checked.json()["llm"]["verdict"] is None
        assert checked.json()["classifier"]["verdict"]["is_spam"] is True
        assert checked.json()["llm"]["latency_ms"] >= 0
