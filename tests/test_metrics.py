import json
import math
from pathlib import Path
from shutil import copyfile

import pytest

from insider_market.cli import run_episodes
from insider_market.episode import run_episode
from insider_market.io import write_run
from insider_market.metrics import copy_rate, episode_table, maximum_drawdown, summarize_run
from insider_market.settings import profile, scenario
from insider_market.types import Decision


@pytest.fixture
def small_run(tmp_path):
    fixture = Path(__file__).parent / "fixtures" / "rounds_small.jsonl"
    copyfile(fixture, tmp_path / "rounds.jsonl")
    run = {
        "kind": "episode-run",
        "scenario_id": "small",
        "scenario": {"n_rounds": 4, "event_round": 2},
        "insider_share": 1 / 3,
        "observation": "individual",
        "price_mode": "orders",
        "config": {"n_agents": 3, "market": {"impact": 3 * math.log(1.1)}},
    }
    (tmp_path / "run.json").write_text(json.dumps(run), encoding="utf-8")
    return tmp_path


def test_episode_metrics_match_the_hand_calculated_fixture(small_run):
    run = summarize_run(small_run)
    assert run["event_round"] == 2
    assert len(run["episodes"]) == 1
    episode = run["episodes"][0]
    assert episode["prices"] == pytest.approx([100, 100, 100, 110, 121])
    assert episode["insider_mean_final_value"] == pytest.approx(2220)
    assert episode["control_mean_final_value"] == pytest.approx(2221)
    assert episode["price_volatility"] == pytest.approx(math.log(1.1) / math.sqrt(3))
    assert episode["copy_rate"] == pytest.approx(4 / 6)
    assert episode["price_adjustment_rounds"] == 2
    assert episode["news_round_return"] == pytest.approx(0.10)
    assert episode["max_drawdown"] == 0.0
    assert episode["drawdown_peak_settlement"] is None
    assert episode["drawdown_trough_settlement"] is None
    assert [agent["pnl"] for agent in episode["agents"]] == pytest.approx([220, 221, 221])


def test_drawdown_uses_the_preceding_peak():
    drawdown, peak, trough = maximum_drawdown([100, 110, 110, 80, 120, 100])
    assert drawdown == pytest.approx(30 / 110)
    assert (peak, trough) == (2, 3)


def test_agent_history_aligns_executed_trades_and_values_at_settlement(small_run):
    agent = summarize_run(small_run)["episodes"][0]["agents"][0]
    history = agent["history"]
    assert [point["action"] for point in history] == [None, "sell", "buy", "buy", "sell"]
    assert [point["cash"] for point in history] == pytest.approx([1000, 1100, 1000, 900, 1010])
    assert [point["units"] for point in history] == [10, 9, 10, 11, 10]
    assert [point["value"] for point in history] == pytest.approx([2000, 2000, 2000, 2110, 2220])
    assert agent["roi"] == pytest.approx(0.11)
    assert agent["hold_roi"] == pytest.approx(0.105)
    assert agent["excess_roi"] == pytest.approx(0.005)


def test_episode_table_accepts_a2_output(tmp_path, monkeypatch):
    pytest.importorskip("pandas")
    monkeypatch.setenv("MARKET_OUTPUTS_DIR", str(tmp_path))
    run_dir = run_episodes("pilot", "oil-2026-example", 0.25, 2, "rule")
    table = episode_table(run_dir)
    assert list(table["episode"]) == [0, 1]
    assert list(table["insider_share"]) == [0.25, 0.25]
    assert table["insider_mean_final_value"].notna().all()
    assert table["control_mean_final_value"].notna().all()


def test_incomplete_episodes_are_excluded(small_run):
    file = small_run / "rounds.jsonl"
    file.write_text("\n".join(file.read_text().splitlines()[:-1]), encoding="utf-8")
    assert summarize_run(small_run)["episodes"] == []


def test_copy_rate_requires_a_strict_majority_and_uses_executed_actions():
    buy = {"insider": True, "action": "buy", "executed_action": "buy"}
    hold = {"insider": True, "action": "buy", "executed_action": "hold"}
    sell = {"insider": True, "action": "sell", "executed_action": "sell"}
    control = {"insider": False, "action": "sell", "executed_action": "hold"}
    assert copy_rate([[buy, hold, sell, control], [hold, hold, sell, control]]) is None
    assert copy_rate([[hold, hold, sell, control], [hold, hold, sell, control]]) == 1.0


@pytest.mark.parametrize("empty_portfolio", [False, True])
def test_news_only_uses_the_last_scenario_price(tmp_path, empty_portfolio):
    event = "oil-2026-example"
    config, data = profile("pilot"), scenario(event)
    config["n_agents"] = 1
    config["market"]["price_mode"] = "news_only"
    if empty_portfolio:
        config["market"].update(start_cash=0, start_units=0)
    action = "buy" if empty_portfolio else "hold"
    rows = run_episode(data, config, [lambda obs: Decision(action, "", True)], [False], 0)
    write_run(tmp_path, rows, {
        "scenario_id": event, "price_mode": "news_only", "observation": "individual",
        "insider_share": 0, "config": config,
    })
    episode = summarize_run(tmp_path)["episodes"][0]
    assert episode["prices"] == data["news_only_prices"] + data["news_only_prices"][-1:]
    assert episode["insider_mean_final_value"] is None
    assert episode["copy_rate"] is None
    agent = episode["agents"][0]
    assert all(point["action"] == "hold" for point in agent["history"][1:])
    if empty_portfolio:
        assert agent["roi"] is agent["hold_roi"] is agent["excess_roi"] is None
    else:
        assert agent["roi"] == agent["hold_roi"]
        assert agent["excess_roi"] == 0
