"""The only place that talks to a language model (LM Studio or any OpenAI-compatible server)."""

import os
import time

from openai import APIConnectionError, OpenAI, omit


def _client(base_url: str) -> OpenAI:
    key = os.environ.get("MARKET_LLM_API_KEY") or "not-needed"
    return OpenAI(base_url=base_url, api_key=key, timeout=60.0, max_retries=1)


def _headers() -> dict:
    # LM Studio rejects made-up tokens, so without a key we send no Authorization header at all.
    return {} if os.environ.get("MARKET_LLM_API_KEY") else {"Authorization": omit}


def list_models(base_url: str) -> list[str]:
    try:
        with _client(base_url) as client:
            return [model.id for model in client.models.list(extra_headers=_headers()).data]
    except APIConnectionError as error:
        raise RuntimeError(f"No model server at {base_url}. Is LM Studio running?") from error


def find_model(name: str, served: list[str]) -> str:
    """LM Studio may add a folder to the name, for example insider-market/<name>."""
    matches = [model for model in served if model == name or model.endswith(f"/{name}")]
    if len(matches) != 1:
        raise RuntimeError(f"Load {name} in LM Studio first. Served now: {served}")
    return matches[0]


def chat(
    base_url: str,
    model: str,
    messages: list[dict],
    temperature: float = 0.7,
    max_tokens: int = 120,
    seed: int | None = None,
    reasoning_effort: str | None = None,
    response_format: dict | None = None,
) -> tuple[str, float]:
    """Return the reply and how many seconds it took."""
    optional = {
        "seed": seed, "reasoning_effort": reasoning_effort, "response_format": response_format,
    }
    start = time.perf_counter()
    with _client(base_url) as client:
        response = client.chat.completions.create(
            model=model, messages=messages, temperature=temperature, max_tokens=max_tokens,
            extra_headers=_headers(),
            **{key: value for key, value in optional.items() if value is not None},
        )
    return response.choices[0].message.content or "", time.perf_counter() - start
