"""One episode: the same group of agents trades for a fixed number of rounds."""

import random
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict

from insider_market.market import initial_state, settle
from insider_market.types import Action, MarketState, Observation, Policy


def choose_insiders(n_agents: int, share: float, seed: int) -> list[bool]:
    """Pick the insider seats. A larger share keeps the insiders of a smaller one."""
    order = list(range(n_agents))
    random.Random(seed).shuffle(order)
    chosen = set(order[: round(share * n_agents)])
    return [agent in chosen for agent in range(n_agents)]


def observe(
    state: MarketState, agent: int, last_orders: list[Action], scenario: dict, mode: str
) -> Observation:
    """What this agent sees now: prices, its portfolio, others' last orders and past news."""
    others = [order for seat, order in enumerate(last_orders) if seat != agent]
    if mode == "aggregate":
        others = {action: others.count(action) for action in ("buy", "hold", "sell")}
    news = [item["text"] for item in scenario["news"] if item["round"] <= state.round]
    portfolio = state.portfolios[agent]
    return Observation(
        state.round, list(state.price_history), portfolio.cash, portfolio.units, others, news
    )


def run_episode(
    scenario: dict, config: dict, agents: list[Policy], insiders: list[bool], episode: int = 0
) -> list[dict]:
    """Play all rounds and return one log row per agent and round."""
    market = config["market"]
    state = initial_state(
        len(agents), scenario["start_price"], market["start_cash"], market["start_units"]
    )
    last_orders: list[Action] = ["hold"] * len(agents)
    log = []

    for round_id in range(scenario["n_rounds"]):
        # 1. Everyone looks at the same market at the same moment.
        views = [
            observe(state, agent, last_orders, scenario, market["observation"])
            for agent in range(len(agents))
        ]

        # 2. Everyone decides. Calls run in parallel, nobody sees the others' current choice.
        with ThreadPoolExecutor(config["llm"]["concurrency"]) as pool:
            decisions = list(pool.map(lambda agent, view: agent(view), agents, views))

        # 3. All orders are settled together and the price moves.
        next_price = None
        if market["price_mode"] == "news_only":  # orders do not matter, the price path is given
            path = scenario["news_only_prices"]
            next_price = path[min(round_id + 1, len(path) - 1)]
        new_state, executed = settle(
            state, [decision.action for decision in decisions], market["impact"], next_price
        )

        # 4. Log the state before settlement together with the decision.
        for agent, decision in enumerate(decisions):
            log.append(
                {
                    "episode": episode,
                    "round": round_id,
                    "agent": agent,
                    "insider": insiders[agent],
                    **asdict(decision),
                    "executed_action": executed[agent],
                    "price": state.price,
                    "cash": state.portfolios[agent].cash,
                    "units": state.portfolios[agent].units,
                }
            )

        # 5. The executed orders become public in the next round.
        state, last_orders = new_state, executed
    return log
