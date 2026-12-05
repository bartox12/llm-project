"""Rule-based agents that exercise the episode loop without an LLM (A2)."""

import random

from insider_market.types import Decision, Observation, Policy


def random_policy(rng: random.Random) -> Policy:
    def decide(obs: Observation) -> Decision:
        return Decision(rng.choice(["buy", "hold", "sell"]), "Random choice.", True)

    return decide


def momentum_policy() -> Policy:
    def decide(obs: Observation) -> Decision:
        if len(obs.price_history) < 2 or obs.price_history[-1] == obs.price_history[-2]:
            return Decision("hold", "Price did not move last round.", True)
        if obs.price_history[-1] > obs.price_history[-2]:
            return Decision("buy", "Price rose last round.", True)
        return Decision("sell", "Price fell last round.", True)

    return decide
