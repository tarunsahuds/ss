"""LLM client that prefers Azure OpenAI, falls back to plain OpenAI, then to
deterministic stubs if no credentials are configured. This keeps the pipeline
runnable everywhere.
"""
from __future__ import annotations

import json
from typing import Any

from .config import get_settings


def _client():
    """Return (client, chat_model_name) or (None, None) if not configured."""
    settings = get_settings()
    if settings.azure_openai_api_key and settings.azure_openai_endpoint:
        from openai import AzureOpenAI

        client = AzureOpenAI(
            api_key=settings.azure_openai_api_key,
            api_version=settings.azure_openai_api_version,
            azure_endpoint=settings.azure_openai_endpoint,
        )
        return client, settings.azure_openai_deployment
    if settings.openai_api_key:
        from openai import OpenAI

        return OpenAI(api_key=settings.openai_api_key), settings.openai_model
    return None, None


def chat_json(
    system: str,
    user: str,
    *,
    schema_hint: str | None = None,
    temperature: float = 0.1,
    fallback: dict | None = None,
) -> dict[str, Any]:
    """Call the chat API and parse a JSON object response.

    On any failure (no creds, parse error, API error) returns `fallback`.
    """
    client, model = _client()
    if client is None:
        return dict(fallback or {})

    sys = system
    if schema_hint:
        sys = f"{system}\n\nReturn STRICT JSON matching this shape:\n{schema_hint}"
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": sys},
                {"role": "user", "content": user},
            ],
            response_format={"type": "json_object"},
            temperature=temperature,
        )
        content = resp.choices[0].message.content or "{}"
        return json.loads(content)
    except Exception:
        return dict(fallback or {})


def chat_text(system: str, user: str, *, temperature: float = 0.2, fallback: str = "") -> str:
    client, model = _client()
    if client is None:
        return fallback
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=temperature,
        )
        return (resp.choices[0].message.content or "").strip() or fallback
    except Exception:
        return fallback
