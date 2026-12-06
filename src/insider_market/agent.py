"""LLM agent that plugs into the episode loop as a Policy (A4)."""

from openai import APIConnectionError

from insider_market import llm
from insider_market.prompt import build_messages, parse_decision
from insider_market.types import Decision, Observation, Policy


def llm_policy(
    base_url: str,
    model: str,
    instrument: str,
    temperature: float,
    max_tokens: int,
    reasoning_effort: str | None = None,
    latencies: list[float] | None = None,
) -> Policy:
    def decide(obs: Observation) -> Decision:
        try:
            # llm.client already retries a failed connection once (max_retries=1).
            reply, seconds = llm.chat(
                base_url,
                model,
                build_messages(obs, instrument),
                temperature=temperature,
                max_tokens=max_tokens,
                reasoning_effort=reasoning_effort,
            )
        except APIConnectionError as error:
            raise RuntimeError(
                f"Model server at {base_url} is not reachable after one retry; run stopped. "
                "Check that LM Studio is running."
            ) from error
        if latencies is not None:
            latencies.append(seconds)
        return parse_decision(reply)

    return decide
