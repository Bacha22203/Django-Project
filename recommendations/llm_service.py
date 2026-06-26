"""OpenRouter LLM gateway with JSON validation."""

import json
import logging
import re
import time

import httpx
from django.conf import settings
from pydantic import ValidationError

from recommendations.schemas import RecommendationPayload

logger = logging.getLogger("hope_youth")

MAX_LLM_RETRIES = 2
MAX_RETRY_WAIT_SECONDS = 15


class LLMServiceError(Exception):
    """Raised when the LLM gateway fails or returns invalid data."""


INSUFFICIENT_EVIDENCE_MESSAGE = (
    "Not enough relevant guidance was found in the school protocols for this case."
)

SYSTEM_PROMPT = """You are a decision-support assistant for Tunisian school counselors.
You help draft supportive, non-punitive, family-centered intervention ideas.
You must NEVER invent policies, organizations, or citations.
Use ONLY the retrieved source documents provided in the user message.
If the retrieved sources do not contain enough information, set insufficient_evidence to true,
set recommended_actions to an empty list, and set risk_assessment_summary and justification
to explain that evidence is insufficient.
Return valid JSON only — no markdown fences or extra prose."""


def _retry_wait_seconds(response: httpx.Response) -> float | None:
    if response.status_code != 429:
        return None
    try:
        metadata = response.json().get("error", {}).get("metadata", {})
        raw_wait = metadata.get("retry_after_seconds")
        if raw_wait is not None:
            return min(float(raw_wait), MAX_RETRY_WAIT_SECONDS)
    except (json.JSONDecodeError, TypeError, ValueError):
        pass
    retry_header = response.headers.get("Retry-After")
    if retry_header:
        try:
            return min(float(retry_header), MAX_RETRY_WAIT_SECONDS)
        except ValueError:
            return None
    return 5.0


def _post_chat_completion(
    client: httpx.Client,
    *,
    url: str,
    headers: dict,
    payload: dict,
) -> httpx.Response:
    last_response: httpx.Response | None = None
    for attempt in range(MAX_LLM_RETRIES + 1):
        response = client.post(url, headers=headers, json=payload)
        last_response = response
        if response.status_code == 429 and attempt < MAX_LLM_RETRIES:
            wait_seconds = _retry_wait_seconds(response)
            if wait_seconds:
                logger.info(
                    "LLM rate limited; retrying",
                    extra={"attempt": attempt + 1, "wait_seconds": wait_seconds},
                )
                time.sleep(wait_seconds)
                continue
        response.raise_for_status()
        return response
    assert last_response is not None
    last_response.raise_for_status()
    return last_response


def _extract_json(raw: str) -> dict:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return json.loads(text)


def _build_user_prompt(*, student_context: str, retrieved_sources: str) -> str:
    schema_hint = """
Return JSON matching this shape:
{
  "risk_assessment_summary": "string",
  "recommended_actions": [
    {
      "title": "string",
      "description": "string",
      "priority": "low|medium|high",
      "citations": [
        {"document_name": "string", "page": 1, "source_file": "filename.pdf", "excerpt": "short quote"}
      ]
    }
  ],
  "justification": "string",
  "overall_citations": [],
  "insufficient_evidence": false
}

Use ONLY the provided retrieved documents. If the information is not present in the retrieved sources,
respond with insufficient_evidence true and recommended_actions [].
Do not invent policies, organizations, recommendations, or citations. Return JSON only.
"""
    return (
        "=== STUDENT INFORMATION (synthetic case data) ===\n"
        f"{student_context}\n\n"
        "=== RETRIEVED SOURCES ===\n"
        f"{retrieved_sources}\n\n"
        f"{schema_hint}"
    )


def generate_recommendation(
    *,
    student_context: str,
    retrieved_chunks: list[dict],
) -> RecommendationPayload:
    from recommendations.rag_service import format_chunks_for_prompt

    if not settings.OPENROUTER_API_KEY:
        raise LLMServiceError("OpenRouter API key is not configured.")

    retrieved_sources = format_chunks_for_prompt(retrieved_chunks)
    user_prompt = _build_user_prompt(
        student_context=student_context,
        retrieved_sources=retrieved_sources,
    )

    payload = {
        "model": settings.OPENROUTER_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
    }
    headers = {
        "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://hope-bridge.local",
        "X-Title": settings.PLATFORM_NAME,
    }

    try:
        with httpx.Client(timeout=settings.OPENROUTER_TIMEOUT_SECONDS) as client:
            response = _post_chat_completion(
                client,
                url=f"{settings.OPENROUTER_BASE_URL}/chat/completions",
                headers=headers,
                payload=payload,
            )
            data = response.json()
            content = data["choices"][0]["message"]["content"]
    except httpx.HTTPStatusError as exc:
        detail = exc.response.text[:500] if exc.response is not None else str(exc)
        logger.warning(
            "LLM gateway failure",
            extra={"error": str(exc), "status": exc.response.status_code if exc.response else None},
        )
        raise LLMServiceError(f"{exc} — {detail}") from exc
    except (httpx.HTTPError, KeyError, json.JSONDecodeError) as exc:
        logger.warning("LLM gateway failure", extra={"error": str(exc)})
        raise LLMServiceError(str(exc)) from exc

    try:
        parsed = _extract_json(content)
        recommendation = RecommendationPayload.model_validate(parsed)
    except (json.JSONDecodeError, ValidationError) as exc:
        raise LLMServiceError(f"Invalid LLM JSON: {exc}") from exc

    if recommendation.insufficient_evidence:
        return recommendation

    if not recommendation.has_citations():
        raise LLMServiceError("LLM response missing required citations.")

    return recommendation


def insufficient_evidence_payload() -> RecommendationPayload:
    return RecommendationPayload(
        risk_assessment_summary=INSUFFICIENT_EVIDENCE_MESSAGE,
        recommended_actions=[],
        justification=INSUFFICIENT_EVIDENCE_MESSAGE,
        overall_citations=[],
        insufficient_evidence=True,
    )
