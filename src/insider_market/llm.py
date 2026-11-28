"""Thin wrapper over an OpenAI-compatible endpoint (LM Studio locally, vLLM on WCSS)."""

import os
import time

from openai import OpenAI, omit


def client(base_url: str) -> OpenAI:
    key = os.environ.get("MARKET_LLM_API_KEY")
    return OpenAI(
        base_url=base_url,
        api_key=key or "not-needed",
        timeout=60.0,
        max_retries=1,
    )


def _headers() -> dict:
    # LM Studio rejects fabricated Bearer tokens even when authentication is optional.
    return {} if os.environ.get("MARKET_LLM_API_KEY") else {"Authorization": omit}


def list_models(base_url: str) -> list[str]:
    with client(base_url) as connection:
        return [model.id for model in connection.models.list(extra_headers=_headers()).data]

def resolve_model(wanted: str, served: list[str]) -> str | None:
    """Map a configured model name to the id the server actually reports.

    Exact match wins. Otherwise accept a served id whose last path segment equals
    the wanted name (LM Studio may report "qwen/qwen3-1.7b" for "qwen3-1.7b"),
    but only if exactly one id matches. Never guess between several.
    """
    if wanted in served:
        return wanted
    short = wanted.rsplit("/", 1)[-1]
    matches = [model for model in served if model.rsplit("/", 1)[-1] == short]
    return matches[0] if len(matches) == 1 else None

def chat(
    base_url: str,
    model: str,
    messages: list[dict],
    temperature: float = 0.7,
    max_tokens: int = 120,
    seed: int | None = None,
    reasoning_effort: str | None = None,
) -> tuple[str, float]:
    """Return the reply text and latency in seconds."""
    start = time.perf_counter()
    with client(base_url) as connection:
        response = connection.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            extra_headers=_headers(),
            **({"seed": seed} if seed is not None else {}),
            **({"reasoning_effort": reasoning_effort} if reasoning_effort is not None else {}),
        )
    return response.choices[0].message.content or "", time.perf_counter() - start
