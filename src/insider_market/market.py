"""The market: settle one round of orders and move the price."""

import math

from insider_market.types import Action, MarketState, Portfolio


def initial_state(
    n_agents: int, start_price: float, start_cash: float, start_units: int
) -> MarketState:
    """Everyone starts with the same cash and the same number of units."""
    portfolios = [Portfolio(start_cash, start_units) for _ in range(n_agents)]
    return MarketState(0, start_price, [start_price], portfolios)


def settle(
    state: MarketState, orders: list[Action], impact: float, next_price: float | None = None
) -> tuple[MarketState, list[Action]]:
    """Execute one order per agent. Returns the new state and the orders that really happened."""
    executed, portfolios = [], []
    for order, portfolio in zip(orders, state.portfolios, strict=True):
        # 1. An order the agent cannot afford becomes hold (no borrowing, no short selling).
        if order == "buy" and portfolio.cash < state.price:
            order = "hold"
        if order == "sell" and portfolio.units == 0:
            order = "hold"

        # 2. Everybody trades one unit at the same current price.
        change = {"buy": 1, "hold": 0, "sell": -1}[order]
        portfolios.append(
            Portfolio(portfolio.cash - change * state.price, portfolio.units + change)
        )
        executed.append(order)

    # 3. The price moves with the order imbalance: p * exp(impact * (buys - sells) / agents).
    if next_price is None:
        imbalance = executed.count("buy") - executed.count("sell")
        next_price = state.price * math.exp(impact * imbalance / len(orders))

    # 4. The new price is what agents see in the next round.
    new_state = MarketState(
        state.round + 1, next_price, [*state.price_history, next_price], portfolios
    )
    return new_state, executed
