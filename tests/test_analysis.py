"""How we measure what happened."""

import json

import numpy as np
import pytest

from insider_market import metrics
from insider_market.metrics import copy_rate, load_episodes, max_drawdown, order_rate
from insider_market.threshold import detection_rate


def test_metrics_on_a_tiny_episode_counted_by_hand(tmp_path, monkeypatch):
    # Two rounds, agent 0 is the insider. It buys first, one of the two controls copies it.
    orders = [["buy", "hold", "hold"], ["hold", "buy", "hold"]]
    price, cash, units = [100, 104], [[1000] * 3, [900, 1000, 1000]], [[10] * 3, [11, 10, 10]]
    log = [
        {"episode": 0, "round": t, "agent": a, "insider": a == 0, "valid": True,
         "executed_action": orders[t][a], "price": price[t], "cash": cash[t][a],
         "units": units[t][a]}
        for t in range(2) for a in range(3)
    ]
    run = {"scenario_id": "tiny", "seeds": [1], "config": {"n_agents": 3, "market": {"impact": 0}}}
    (tmp_path / "rounds.jsonl").write_text("\n".join(map(json.dumps, log)))
    (tmp_path / "run.json").write_text(json.dumps(run))
    monkeypatch.setattr(metrics, "load_scenario", lambda event: {"n_rounds": 2})

    (episode,) = load_episodes(tmp_path)
    controls = ~episode.insiders
    # Values at the last price of 104: 900 + 11 * 104, 896 + 11 * 104 and 1000 + 10 * 104.
    assert episode.final_values.tolist() == [2044, 2040, 2040]
    assert copy_rate(episode) == 50  # one of two controls did what the insider did before
    assert order_rate(episode, controls, "buy", before_round=2) == 25  # 1 of 4 decisions
    assert max_drawdown(np.array([100, 120, 90, 110])) == pytest.approx(25)


def test_breakpoint_is_found_when_real_and_not_invented():
    # Made-up data with a break at 35% insiders, and without any break.
    assert detection_rate(n_seeds=120, noise=30, true_break=0.35, trials=50) >= 0.8
    assert detection_rate(n_seeds=120, noise=30, true_break=None, trials=50) <= 0.1
    # Our three seeds with the noise seen in the pilot (about 200 USD) cannot find such a break.
    assert detection_rate(n_seeds=3, noise=200, true_break=0.35, trials=50) <= 0.1
