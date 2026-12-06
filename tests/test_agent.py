import json
import time

import httpx
import pytest
from openai import APIConnectionError

from insider_market import cli, llm
from insider_market.agent import llm_policy
from insider_market.episode import decide_all
from insider_market.settings import profile
from insider_market.types import Decision, Observation

OBS = Observation(3, [100.0, 101.0], 1000.0, 10, ["hold", "buy"], ["Oil is stable."])


def test_llm_policy_sends_prompt_and_parses_reply(monkeypatch):
    sent = {}

    def chat(base_url, model, messages, **kwargs):
        sent.update(model=model, messages=messages, **kwargs)
        return '{"action": "SELL", "reason": "Price looks high."}', 0.5

    monkeypatch.setattr(llm, "chat", chat)
    latencies = []
    policy = llm_policy("http://x/v1", "m", "Brent crude", 0.7, 120, "none", latencies)
    assert policy(OBS) == Decision("sell", "Price looks high.", True)
    assert latencies == [0.5]
    assert sent["model"] == "m" and sent["temperature"] == 0.7 and sent["max_tokens"] == 120
    assert "Brent crude" in sent["messages"][1]["content"]
    assert sent["seed"] is None


def test_llm_policy_seed_is_stable_per_round_and_changes_between_rounds(monkeypatch):
    seeds = []

    def chat(base_url, model, messages, **kwargs):
        seeds.append(kwargs["seed"])
        return '{"action": "hold"}', 0.1

    monkeypatch.setattr(llm, "chat", chat)
    policy = llm_policy("http://x/v1", "m", "Brent crude", 0.7, 120, seed=7)
    for round_id in (3, 3, 4):
        policy(Observation(round_id, [100.0], 1000.0, 10, [], []))
    assert seeds[0] == seeds[1] != seeds[2]
    assert all(0 <= seed < 2**32 for seed in seeds)


def test_unreadable_reply_becomes_invalid_hold(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *args, **kwargs: ("I am not sure.", 0.1))
    decision = llm_policy("http://x/v1", "m", "Brent crude", 0.7, 120)(OBS)
    assert decision.action == "hold" and not decision.valid


def test_connection_error_stops_the_run(monkeypatch):
    def chat(*args, **kwargs):
        raise APIConnectionError(request=httpx.Request("POST", "http://x/v1"))

    monkeypatch.setattr(llm, "chat", chat)
    with pytest.raises(RuntimeError, match="not reachable"):
        llm_policy("http://x/v1", "m", "Brent crude", 0.7, 120)(OBS)


def test_decide_all_keeps_agent_order_with_threads():
    def slow(action, seconds):
        def decide(obs):
            time.sleep(seconds)
            return Decision(action, "", True)

        return decide

    policies = [slow("buy", 0.05), slow("hold", 0.0), slow("sell", 0.02)]
    decisions = decide_all(policies, [OBS] * 3, concurrency=3)
    assert [decision.action for decision in decisions] == ["buy", "hold", "sell"]


def test_llm_run_gives_insiders_and_controls_their_own_models(tmp_path, monkeypatch):
    config = profile("pilot")
    config["llm"] |= {"control_model": "control-model", "insider_model": "insider-model"}
    monkeypatch.setattr(cli, "profile", lambda name: config)
    monkeypatch.setenv("MARKET_OUTPUTS_DIR", str(tmp_path))
    monkeypatch.setattr(llm, "list_models", lambda url: ["control-model", "insider-model"])

    seeds = []

    def chat(base_url, model, messages, **kwargs):
        seeds.append(kwargs["seed"])
        return json.dumps({"action": "buy" if model == "insider-model" else "hold"}), 0.2

    monkeypatch.setattr(llm, "chat", chat)
    run_dir = cli.run_episodes("pilot", "oil-2026-example", 0.25, 1, "llm")
    records = [json.loads(line) for line in (run_dir / "rounds.jsonl").read_text().splitlines()]
    assert len(records) == 20 * 15
    assert all((record["action"] == "buy") == record["insider"] for record in records)
    metadata = json.loads((run_dir / "run.json").read_text())
    assert metadata["model_ids"] == {"control": "control-model", "insider": "insider-model"}
    assert metadata["llm_calls"] == 300 and metadata["invalid_answers"] == 0
    assert metadata["mean_latency_s"] == pytest.approx(0.2)
    assert len(set(seeds)) == 300


def test_missing_model_stops_before_the_run(monkeypatch):
    monkeypatch.setattr(llm, "list_models", lambda url: ["something-else"])
    with pytest.raises(SystemExit, match="not served"):
        cli.served_models(profile("pilot")["llm"])
