"""Thin wrapper over an OpenAI-compatible endpoint (LM Studio locally, vLLM on WCSS)."""

import time

from openai import OpenAI


def client(base_url: str) -> OpenAI:
    # Local servers ignore the key, but the SDK requires one.
    return OpenAI(base_url=base_url, api_key="not-needed")


def list_models(base_url: str) -> list[str]:
    return [model.id for model in client(base_url).models.list().data]


def chat(base_url: str, model: str, messages: list[dict], temperature: float = 0.7,
         max_tokens: int = 120) -> tuple[str, float]:
    """Return the reply text and latency in seconds."""
    start = time.perf_counter()
    response = client(base_url).chat.completions.create(
        model=model, messages=messages, temperature=temperature, max_tokens=max_tokens
    )
    return response.choices[0].message.content or "", time.perf_counter() - start
