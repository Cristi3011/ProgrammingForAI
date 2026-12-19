"""Shared text-rewriting operation for the HTTP API and MCP tools."""

import json
import logging
import os

import requests
from fastapi import HTTPException
from pydantic import ValidationError

from app.domain.models import RewriteProposal

logger = logging.getLogger(__name__)


def funnyfy_text(text: str, sender=None) -> dict:
    """Rewrite text through the configured LLM and validate its tool response."""
    url = os.environ.get("LLM_URL", "http://localhost:1234/v1/chat/completions")
    model = os.environ.get("LLM_MODEL", "google/gemma-4-e2b")
    timeout = float(os.environ.get("LLM_TIMEOUT_SECONDS", "30"))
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
                    "parameters": RewriteProposal.model_json_schema(),
                },
            }
        ],
        "tool_choice": "required",
    }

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
        except OSError:
            raise HTTPException(status_code=503, detail="LLM server is unreachable")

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
            logger.warning(
                "LLM attempt %s returned an invalid rewrite tool call", attempt + 1
            )

    if proposal is None:
        raise HTTPException(status_code=502, detail="LLM did not return a valid tool call")

    return {
        "original": text,
        "rewritten": proposal.rewritten_text,
        "style": proposal.style,
        "model": model,
    }
