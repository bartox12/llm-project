"""Pure one-unit market settlement."""

import math

from insider_market.types import Action, MarketState, Portfolio


def initial_state(n_agents, start_price, start_cash, start_units) -> MarketState:
    if n_agents < 1 or not math.isfinite(start_price) or start_price <= 0:
        raise ValueError("A market needs agents and a finite positive price.")
    if not math.isfinite(start_cash) or start_cash < 0 or start_units < 0:
        raise ValueError("Starting portfolios must be nonnegative.")
    return MarketState(
        0, start_price, [start_price], [Portfolio(start_cash, start_units) for _ in range(n_agents)]
    )


def settle(
    state, actions: list[Action], impact: float, next_price: float | None = None
) -> tuple[MarketState, list[Action]]:
    if not actions or len(actions) != len(state.portfolios):
        raise ValueError("Supply one action per agent.")
    if not math.isfinite(impact) or impact < 0:
        raise ValueError("Impact must be finite and nonnegative.")
    if any(action not in {"buy", "hold", "sell"} for action in actions):
        raise ValueError("Unknown market action.")
    executed, portfolios = [], []
    for action, portfolio in zip(actions, state.portfolios, strict=True):
        if (action == "buy" and portfolio.cash < state.price) or (
            action == "sell" and portfolio.units == 0
        ):
            action = "hold"
        delta = {"buy": 1, "hold": 0, "sell": -1}[action]
        portfolios.append(Portfolio(portfolio.cash - delta * state.price, portfolio.units + delta))
        executed.append(action)
    price = (
        next_price
        if next_price is not None
        else state.price
        * math.exp(impact * (executed.count("buy") - executed.count("sell")) / len(actions))
    )
    if not math.isfinite(price) or price <= 0:
        raise ValueError("Settlement produced a nonfinite or nonpositive price.")
    return MarketState(state.round + 1, price, [*state.price_history, price], portfolios), executed
