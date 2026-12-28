"""Agents. An agent is a function: observation in, decision out."""

import random
import zlib

from insider_market import llm
from insider_market.prompt import build_messages, parse_decision
from insider_market.types import Decision, Observation, Policy


def llm_agent(llm_config: dict, model: str, instrument: str, seed: int, latencies: list) -> Policy:
    """An agent played by a language model. An insider only differs in `model`."""

    def decide(obs: Observation) -> Decision:
        # 1. The same agent in the same round always gets the same sampling seed.
        call_seed = zlib.crc32(f"{seed}:{obs.round}".encode())

        # 2. Ask the model.
        reply, seconds = llm.chat(
            llm_config["base_url"], model, build_messages(obs, instrument),
            temperature=llm_config["temperature"], max_tokens=llm_config["max_tokens"],
            seed=call_seed, reasoning_effort=llm_config["reasoning_effort"],
        )
        latencies.append(seconds)

        # 3. Read the decision out of the reply.
        return parse_decision(reply)

    return decide


def random_agent(seed: str) -> Policy:
    """Trades at random. Lets us run the market without a language model."""
    rng = random.Random(seed)
    return lambda obs: Decision(rng.choice(["buy", "hold", "sell"]), "Random choice.", True)


def momentum_agent() -> Policy:
    """Buys after a price rise, sells after a fall."""

    def decide(obs: Observation) -> Decision:
        before, now = [obs.price_history[0], *obs.price_history][-2:]
        action = "buy" if now > before else "sell" if now < before else "hold"
        return Decision(action, "Follows the last price move.", True)

    return decide
