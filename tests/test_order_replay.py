import json
import math

import pytest

from insider_market.order_replay import branch, replay_seed
from insider_market.settings import profile


def market():
    return {
        "prices": [100.0],
        "agents": [
            {"insider": False, "history": [{"cash": 1000, "units": 10}, {"action": "hold"}]}
            for _ in range(3)
        ],
    }


def test_branches_only_move_focal_position_and_price():
    source = market()
    flat, _ = branch(source, 0, 1, "hold", 0.1)
    up, orders = branch(source, 0, 1, "buy", 0.1)
    assert orders == ["hold", "buy", "hold"]
    assert flat.price == 100
    assert up.price == pytest.approx(100 * math.exp(0.1 / 3))
    assert up.portfolios[0] == flat.portfolios[0]
    assert up.portfolios[1].units == 11
    assert source == market()


def test_exclude_nonhold_and_insider_sources():
    source = market()
    source["agents"][1]["history"][1]["action"] = "sell"
    with pytest.raises(ValueError, match="held"):
        branch(source, 0, 1, "buy", 0.1)
    source["agents"][0]["insider"] = True
    with pytest.raises(ValueError, match="all-control"):
        branch(source, 0, 1, "buy", 0.1)


def test_same_seeds_hidden_prompts_and_visible_continuation():
    data = {"instrument": "demo", "event_round": 3, "news": [{"round": 3, "text": "later"}]}
    settings = profile("sweep") | {"n_agents": 3}

    def ask(requests):
        return [{"reply": "bad reply"} for _ in requests]

    rows, trace = replay_seed(data, market(), 142, {"round": 0, "action": "buy"}, settings, ask)
    assert len(rows) == 6
    assert all(r["peers"] == r["invalid"] == r["hold"] == 2 for r in rows)
    assert [r["visible"] for r in rows] == [False, True, True] * 2
    assert [r["round"] for r in rows] == [1, 1, 2] * 2
    for i in [0, 3]:
        visible = {r["agent"]: r for r in trace[i + 1]["requests"]}
        assert len(visible) == 3 and len(trace[i]["requests"]) == 2
        for req in trace[i]["requests"]:
            other = visible[req["agent"]]
            assert req["call_seed"] == other["call_seed"]
            shown = json.loads(other["messages"][1]["content"].removesuffix("\n/no_think"))
            orders = shown.pop("others_last")
            assert orders.count("buy") == int(i == 3)
            assert shown["news"] == []
            assert shown == json.loads(req["messages"][1]["content"].removesuffix("\n/no_think"))
    for left, right in zip(trace[0]["requests"], trace[3]["requests"], strict=True):
        assert left["call_seed"] == right["call_seed"]
