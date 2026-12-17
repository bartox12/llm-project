import json
import random

import pytest

from insider_market import cli
from insider_market.episode import assign_insiders, observe, run_episode
from insider_market.io import write_run
from insider_market.market import initial_state
from insider_market.rules import momentum_policy, random_policy
from insider_market.settings import profile, scenario
from insider_market.types import Decision

FIELDS = {"episode", "round", "agent", "insider", "action", "valid", "reason", "price", "cash"}
FIELDS |= {"units", "executed_action"}


def test_assign_insiders_picks_exact_count_and_repeats_with_seed():
    insiders = assign_insiders(20, 0.25, seed=42)
    assert sum(insiders) == 5
    assert insiders == assign_insiders(20, 0.25, seed=42)
    assert assign_insiders(20, 0.0, seed=1) == [False] * 20
    assert assign_insiders(20, 1.0, seed=1) == [True] * 20


def test_larger_share_keeps_the_insiders_of_a_smaller_one():
    small, large = assign_insiders(20, 0.10, seed=3), assign_insiders(20, 0.50, seed=3)
    assert all(big for little, big in zip(small, large, strict=True) if little)


def test_assign_insiders_rejects_bad_share():
    with pytest.raises(ValueError):
        assign_insiders(20, 1.5, seed=1)


def test_observe_shows_others_but_not_self():
    state = initial_state(4, 100.0, 1000.0, 10)
    last = ["buy", "sell", "hold", "buy"]
    individual = observe(state, 1, last, ["news"], "individual")
    assert individual.others_last == ["buy", "hold", "buy"]
    assert (individual.cash, individual.units, individual.news) == (1000.0, 10, ["news"])
    aggregate = observe(state, 1, last, [], "aggregate")
    assert aggregate.others_last == {"buy": 2, "hold": 1, "sell": 0}
    individual.price_history.append(1.0)
    assert state.price_history == [100.0]
    with pytest.raises(ValueError):
        observe(state, 1, last, [], "secret")


def rule_policies(n_agents, seed):
    return [
        random_policy(random.Random(f"{seed}:{agent}")) if agent % 2 == 0 else momentum_policy()
        for agent in range(n_agents)
    ]


def test_episode_writes_one_complete_record_per_agent_and_round():
    config, data = profile("pilot"), scenario("oil-2026-example")
    insiders = assign_insiders(6, 0.5, seed=1)
    records = run_episode(data, config, rule_policies(6, 1), insiders, episode=3)
    assert len(records) == 6 * data["n_rounds"]
    assert all(set(record) == FIELDS for record in records)
    assert {record["episode"] for record in records} == {3}
    assert [record["insider"] for record in records[:6]] == insiders
    first_round = [record for record in records if record["round"] == 0]
    assert {record["price"] for record in first_round} == {data["start_price"]}


def test_episode_starts_with_holds_and_releases_news_by_round():
    seen = []

    def spy(obs):
        seen.append(obs)
        return Decision("hold", "", True)

    data = scenario("oil-2026-example")
    run_episode(data, profile("pilot"), [spy, spy], [False, False], episode=0)
    assert seen[0].others_last == ["hold"]
    for obs in seen:
        assert len(obs.news) == sum(item["round"] <= obs.round for item in data["news"])


def test_news_only_mode_follows_scenario_prices_and_still_trades():
    config, data = profile("pilot"), scenario("oil-2026-example")
    config["market"]["price_mode"] = "news_only"
    records = run_episode(data, config, [lambda obs: Decision("buy", "", True)], [False], 0)
    assert [record["price"] for record in records] == data["news_only_prices"]
    assert records[1]["units"] == config["market"]["start_units"] + 1


def test_same_seed_gives_byte_identical_rounds(tmp_path):
    config, data = profile("pilot"), scenario("oil-2026-example")
    for name in ("a", "b"):
        records = run_episode(data, config, rule_policies(20, 42), [False] * 20, episode=0)
        write_run(tmp_path / name, records, {"profile": "pilot"})
    first = (tmp_path / "a" / "rounds.jsonl").read_bytes()
    assert first == (tmp_path / "b" / "rounds.jsonl").read_bytes()
    assert "git_revision" in json.loads((tmp_path / "a" / "run.json").read_text())


def test_run_command_writes_all_episodes(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKET_OUTPUTS_DIR", str(tmp_path))
    run_dir = cli.run_episodes("pilot", "oil-2026-example", 0.25, 2, "rule")
    assert run_dir.parent == tmp_path and run_dir.name.startswith("oil-2026-example-s0.25-")
    records = [json.loads(line) for line in (run_dir / "rounds.jsonl").read_text().splitlines()]
    assert len(records) == 20 * 15 * 2
    assert sum(record["insider"] for record in records) == 5 * 15 * 2
    assert len({record["action"] for record in records}) == 3
    metadata = json.loads((run_dir / "run.json").read_text())
    assert metadata["insider_share"] == 0.25 and metadata["seeds"] == [42, 43]


@pytest.mark.parametrize("size", [10, 15, 20])
def test_override_market_size_records_one_insider(tmp_path, monkeypatch, size):
    monkeypatch.setenv("MARKET_OUTPUTS_DIR", str(tmp_path))
    path = cli.run_episodes("pilot", None, 1 / size, 1, "rule", n_agents=size)
    run = json.loads((path / "run.json").read_text())
    rows = [json.loads(line) for line in (path / "rounds.jsonl").read_text().splitlines()]
    assert run["config"]["n_agents"] == size
    assert len(rows) == size * scenario(run["scenario_id"])["n_rounds"]
    assert sum(row["insider"] for row in rows[:size]) == 1
    assert profile("pilot")["n_agents"] == 20


def test_reject_single_seat():
    with pytest.raises(ValueError, match="two agents"):
        cli.run_episodes("pilot", None, 0, 1, "rule", n_agents=1)
