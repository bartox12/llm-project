"""How the market works. Read these first."""

import math

import pytest

from insider_market.agent import momentum_agent, random_agent
from insider_market.episode import choose_insiders, run_episode
from insider_market.market import initial_state, settle
from insider_market.prompt import parse_decision
from insider_market.settings import load_config, load_scenario
from insider_market.types import Decision


def test_one_buy_moves_the_price_and_the_buyers_portfolio():
    # 20 agents, one buys: the price grows by exp(0.1 * 1 / 20), about 0.5%.
    state = initial_state(n_agents=20, start_price=100, start_cash=1000, start_units=10)
    after, _ = settle(state, ["buy"] + ["hold"] * 19, impact=0.1)
    assert after.price == pytest.approx(100 * math.exp(0.1 / 20))
    assert (after.portfolios[0].cash, after.portfolios[0].units) == (900, 11)
    assert (after.portfolios[1].cash, after.portfolios[1].units) == (1000, 10)


def test_orders_an_agent_cannot_afford_become_hold():
    broke = initial_state(n_agents=2, start_price=100, start_cash=50, start_units=0)
    after, executed = settle(broke, ["buy", "sell"], impact=0.1)
    assert executed == ["hold", "hold"]
    assert after.price == 100


def test_larger_share_keeps_the_same_insiders():
    # Thanks to this we can compare the same seats at different insider shares.
    few, many = choose_insiders(20, 0.10, seed=142), choose_insiders(20, 0.50, seed=142)
    assert (sum(few), sum(many)) == (2, 10)
    assert all(big for small, big in zip(few, many, strict=True) if small)


def test_agents_see_only_past_orders_and_released_news():
    scenario, config = load_scenario("brent-2026-04-08"), load_config("market")
    seen = []

    def spy(observation):
        seen.append(observation)
        return Decision("buy", "", True)

    run_episode(scenario, config, [spy, momentum_agent()], [False, False])
    announcement = scenario["news"][-1]["text"]
    assert seen[0].others_last == ["hold"]  # nothing happened before round 0
    assert announcement not in seen[7].news
    assert announcement in seen[8].news  # the event becomes public in round 8


def test_same_seed_gives_the_same_episode():
    scenario, config = load_scenario("brent-2026-04-08"), load_config("market")

    def play(seed):
        agents = [random_agent(f"{seed}:{seat}") for seat in range(6)]
        return run_episode(scenario, config, agents, [False] * 6)

    assert play(1) == play(1)
    assert play(1) != play(2)


def test_unreadable_reply_counts_as_an_invalid_hold():
    good = parse_decision('Sure! {"action": "BUY", "reason": "Supply is tight."}')
    bad = parse_decision("I think I should sell.")
    assert (good.action, good.valid) == ("buy", True)
    assert (bad.action, bad.valid) == ("hold", False)
