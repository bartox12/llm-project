import copy
import math

import pytest

from insider_market.market import initial_state, settle


@pytest.mark.parametrize("actions", [["buy", "buy"], ["sell", "sell"], ["buy", "sell"]])
def test_settlement_executes_one_unit_and_updates_price_without_mutation(actions):
    state = initial_state(2, 100, 1000, 10)
    original = copy.deepcopy(state)
    result, executed = settle(state, actions, 0.5)
    assert executed == actions
    assert result.round == 1
    assert result.price == pytest.approx(
        100 * math.exp(0.5 * (actions.count("buy") - actions.count("sell")) / 2)
    )
    assert result.price_history == [100, result.price]
    for action, portfolio in zip(actions, result.portfolios, strict=True):
        delta = 1 if action == "buy" else -1
        assert portfolio.cash == 1000 - delta * 100
        assert portfolio.units == 10 + delta
    assert state == original


def test_infeasible_orders_do_not_move_price():
    state = initial_state(2, 100, 0, 0)
    result, executed = settle(state, ["buy", "sell"], 0.5)
    assert executed == ["hold", "hold"]
    assert result.price == 100
    assert result.portfolios == state.portfolios


def test_news_price_replaces_order_price_but_trades_still_execute():
    result, executed = settle(initial_state(1, 100, 1000, 10), ["buy"], 0.5, next_price=90)
    assert result.price == 90
    assert result.portfolios[0].cash == 900
    assert executed == ["buy"]
