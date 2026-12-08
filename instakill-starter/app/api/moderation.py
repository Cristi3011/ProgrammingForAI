"""Endpoints for rewriting and moderation."""

import json
import logging
import os
import time

import requests
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, ValidationError

from app.domain.models import RewriteProposal
from app.spam import ClassifierSpamFilter, LLMSpamFilter

router = APIRouter()
logger = logging.getLogger(__name__)


class FunnyfyRequest(BaseModel):
    text: str = Field(min_length=1, max_length=500)


@router.post("/funnyfy")
def funnyfy(payload: FunnyfyRequest, request: Request) -> dict:
    text = payload.text
    if not text.strip():
        raise HTTPException(status_code=422, detail="text must not be empty")

    url = os.environ.get("LLM_URL", "http://localhost:1234/v1/chat/completions")
    model = os.environ.get("LLM_MODEL", "google/gemma-4-e2b")
    timeout = float(os.environ.get("LLM_TIMEOUT_SECONDS", "30"))
    tool_schema = RewriteProposal.model_json_schema()
    body = {
        "model": model,
        "temperature": 0,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Rewrite the user's short social-media post to be funnier. "
                    "Use exactly the propose_rewrite tool. Do not answer with prose."
                ),
            },
            {"role": "user", "content": text},
        ],
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": "propose_rewrite",
                    "description": "Propose a rewritten social-media post.",
                    "parameters": tool_schema,
                },
            }
        ],
        "tool_choice": "required",
    }

    sender = getattr(request.app.state, "llm_sender", None)
    proposal = None
    for attempt in range(2):
        try:
            request_body = {**body, "temperature": 0 if attempt == 0 else 0.7}
            if sender is None:
                response = requests.post(url, json=request_body, timeout=timeout)
                response.raise_for_status()
                reply = response.json()
            else:
                reply = sender(request_body)
        except (requests.Timeout, TimeoutError):
            raise HTTPException(
                status_code=503, detail="LLM server is unreachable or too slow"
            )
        except requests.ConnectionError:
            raise HTTPException(status_code=503, detail="LLM server is unreachable")
        except requests.RequestException:
            raise HTTPException(
                status_code=502, detail="LLM did not return a valid tool call"
            )

        try:
            message = reply["choices"][0]["message"]
            tool_calls = message.get("tool_calls") or []
            arguments = tool_calls[0]["function"]["arguments"]
            if isinstance(arguments, str):
                arguments = json.loads(arguments)
            proposal = RewriteProposal.model_validate(arguments)
            break
        except (
            KeyError,
            IndexError,
            TypeError,
            json.JSONDecodeError,
            ValidationError,
        ):
            logger.warning("LLM attempt %s returned an invalid rewrite tool call", attempt + 1)

    if proposal is None:
        raise HTTPException(status_code=502, detail="LLM did not return a valid tool call")

    return {
        "original": text,
        "rewritten": proposal.rewritten_text,
        "style": proposal.style,
        "model": model,
    }


def _check_filter(filter_instance, text: str) -> tuple[dict | None, float]:
    started = time.perf_counter()
    try:
        verdict = filter_instance.check(text)
    except Exception:
        logger.exception("Spam filter failed during moderation check")
        verdict = None
    elapsed_ms = (time.perf_counter() - started) * 1000
    if verdict is None:
        return None, elapsed_ms
    if hasattr(verdict, "model_dump"):
        return verdict.model_dump(), elapsed_ms
    if isinstance(verdict, dict):
        return verdict, elapsed_ms
    return {"is_spam": bool(verdict)}, elapsed_ms


@router.post("/moderation/check")
def moderation_check(payload: dict, request: Request) -> dict:
    if not isinstance(payload, dict):
        raise HTTPException(status_code=422, detail="text is required")
    text = payload.get("text")
    if not isinstance(text, str) or not 1 <= len(text) <= 500:
        raise HTTPException(status_code=422, detail="text must contain 1 to 500 characters")

    llm_filter = getattr(request.app.state, "llm_spam_filter", None)
    classifier_filter = getattr(
        request.app.state, "classifier_spam_filter", None
    )
    if llm_filter is None:
        llm_filter = LLMSpamFilter()
    if classifier_filter is None:
        classifier_filter = ClassifierSpamFilter()

    llm_verdict, llm_latency = _check_filter(llm_filter, text)
    classifier_verdict, classifier_latency = _check_filter(
        classifier_filter, text
    )

    return {
        "llm": {"verdict": llm_verdict, "latency_ms": round(llm_latency, 3)},
        "classifier": {
            "verdict": classifier_verdict,
            "latency_ms": round(classifier_latency, 3),
        },
    }
