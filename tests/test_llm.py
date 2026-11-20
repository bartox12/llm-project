import json

import httpx
from openai import OpenAI

from insider_market import llm


def test_local_endpoint_does_not_receive_placeholder_token(monkeypatch):
    monkeypatch.delenv("MARKET_LLM_API_KEY", raising=False)

    def respond(request):
        assert "Authorization" not in request.headers
        return httpx.Response(200, json={"data": [], "object": "list"})

    connection = OpenAI(
        api_key="placeholder",
        base_url="http://localhost:1234/v1",
        http_client=httpx.Client(transport=httpx.MockTransport(respond)),
    )
    monkeypatch.setattr(llm, "client", lambda _: connection)
    assert llm.list_models("http://localhost:1234/v1") == []


def test_configured_endpoint_token_is_used(monkeypatch):
    monkeypatch.setenv("MARKET_LLM_API_KEY", "test-local-token")
    with llm.client("http://localhost:1234/v1") as connection:
        assert connection.auth_headers == {"Authorization": "Bearer test-local-token"}


def test_chat_sends_sampling_and_reasoning_parameters(monkeypatch):
    monkeypatch.delenv("MARKET_LLM_API_KEY", raising=False)

    def respond(request):
        body = json.loads(request.content)
        assert "Authorization" not in request.headers
        assert body["reasoning_effort"] == "none"
        assert body["seed"] == 7
        assert body["max_tokens"] == 120
        return httpx.Response(200, json={"choices": [{"message": {"content": "reply"}}]})

    connection = OpenAI(
        api_key="placeholder",
        base_url="http://localhost:1234/v1",
        http_client=httpx.Client(transport=httpx.MockTransport(respond)),
    )
    monkeypatch.setattr(llm, "client", lambda _: connection)
    text, latency = llm.chat(
        "http://localhost:1234/v1", "test-model", [], seed=7, reasoning_effort="none"
    )
    assert text == "reply" and latency >= 0
