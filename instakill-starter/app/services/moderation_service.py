"""Shared moderation operation for the HTTP API and MCP tools."""

import logging
import time

from app.spam import ClassifierSpamFilter, LLMSpamFilter

logger = logging.getLogger(__name__)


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


def check_moderation(
    text: str,
    llm_filter=None,
    classifier_filter=None,
) -> dict:
    """Run both configured spam checks and return their verdicts and latencies."""
    llm_filter = llm_filter or LLMSpamFilter()
    classifier_filter = classifier_filter or ClassifierSpamFilter()

    llm_verdict, llm_latency = _check_filter(llm_filter, text)
    classifier_verdict, classifier_latency = _check_filter(classifier_filter, text)
    return {
        "llm": {"verdict": llm_verdict, "latency_ms": round(llm_latency, 3)},
        "classifier": {
            "verdict": classifier_verdict,
            "latency_ms": round(classifier_latency, 3),
        },
    }
