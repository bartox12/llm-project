"""Episode loop shared by rule-based and LLM agents (A2)."""

import random
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict

from insider_market.market import initial_state, settle
from insider_market.types import Action, Decision, MarketState, Observation, Policy


def assign_insiders(n_agents: int, share: float, seed: int) -> list[bool]:
    if not 0 <= share <= 1:
        raise ValueError("Insider share must be between 0 and 1.")
    # One shuffled order per seed: a larger share keeps the insiders of a smaller one.
    order = list(range(n_agents))
    random.Random(seed).shuffle(order)
    chosen = set(order[: round(share * n_agents)])
    return [agent in chosen for agent in range(n_agents)]


def observe(
    state: MarketState,
    agent_id: int,
    last_actions: list[Action],
    news: list[str],
    observation_mode: str,
) -> Observation:
    others = [action for agent, action in enumerate(last_actions) if agent != agent_id]
    if observation_mode == "individual":
        others_last = others
    elif observation_mode == "aggregate":
        others_last = {action: others.count(action) for action in ("buy", "hold", "sell")}
    else:
        raise ValueError("Observation mode must be individual or aggregate.")
    portfolio = state.portfolios[agent_id]
    return Observation(
        state.round, list(state.price_history), portfolio.cash, portfolio.units, others_last, news
    )


def decide_all(
    policies: list[Policy], observations: list[Observation], concurrency: int
) -> list[Decision]:
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        return list(pool.map(lambda policy, obs: policy(obs), policies, observations))


def run_episode(
    scenario: dict, config: dict, policies: list[Policy], insiders: list[bool], episode: int
) -> list[dict]:
    if len(insiders) != len(policies):
        raise ValueError("Supply one insider flag per policy.")
    market, n_rounds = config["market"], scenario["n_rounds"]
    state = initial_state(
        len(policies), scenario["start_price"], market["start_cash"], market["start_units"]
    )
    last_actions: list[Action] = ["hold"] * len(policies)
    records = []
    for round_id in range(n_rounds):
        news = [item["text"] for item in scenario["news"] if item["round"] <= round_id]
        observations = [
            observe(state, agent, last_actions, list(news), market["observation"])
            for agent in range(len(policies))
        ]
        decisions = decide_all(policies, observations, config["llm"]["concurrency"])
        next_price = None
        if market["price_mode"] == "news_only":
            # The scenario lists n_rounds prices starting at p[0], so the last round has no
            # p[n_rounds]; the price stays at its last listed value. Open question for Piotr.
            next_price = scenario["news_only_prices"][min(round_id + 1, n_rounds - 1)]
        new_state, executed = settle(
            state, [decision.action for decision in decisions], market["impact"], next_price
        )
        for agent, decision in enumerate(decisions):
            portfolio = state.portfolios[agent]
            records.append(
                {
                    "episode": episode,
                    "round": round_id,
                    "agent": agent,
                    "insider": insiders[agent],
                    **asdict(decision),
                    "executed_action": executed[agent],
                    "price": state.price,
                    "cash": portfolio.cash,
                    "units": portfolio.units,
                }
            )
        state, last_actions = new_state, executed
    return records
