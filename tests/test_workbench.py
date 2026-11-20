import copy
import json

import pytest

from insider_market import llm
from insider_market.prompt import LEGACY_SYSTEM_PROMPT
from insider_market.workbench import Workbench


def session(**config):
    return Workbench(
        {"n_rounds": 2, **config},
        {
            "scenario_id": "test",
            "instrument": "Oil",
            "start_price": 100,
            "news": [{"round": 0, "text": "Public"}, {"round": 1, "text": "Later"}],
        },
        [{"model": "local-test-model", "name": "A"}, {"model": "local-test-model", "name": "B"}],
    )


def test_steps_share_observation_and_settle_only_after_last_agent(monkeypatch):
    calls = []

    def chat(*args, **kwargs):
        calls.append((args, kwargs))
        return '{"action":"buy","reason":"Demand"}', 0.25

    monkeypatch.setattr(llm, "chat", chat)
    work = session(seed=7)
    first = work.step("Custom system prompt")
    assert first["round"] == 0 and first["next_agent"] == 1
    assert first["price"] == 100
    assert first["portfolios"][0]["cash"] == 1000
    assert first["decisions"][0]["executed_action"] is None
    assert work.export()["records"] == []
    second = work.step()
    assert second["round"] == 1 and second["next_agent"] == 0
    assert second["price"] > 100
    assert all(p["cash"] == 900 and p["units"] == 11 for p in second["portfolios"])
    assert calls[0][1]["seed"] == 7 and calls[1][1]["seed"] == 8
    assert calls[0][1]["reasoning_effort"] == "none"
    assert calls[0][0][2][0]["content"] == "Custom system prompt"
    contexts = [json.loads(call[0][2][1]["content"].split("\n/no_think")[0]) for call in calls]
    assert contexts[0] == contexts[1]
    assert contexts[0]["news"] == ["Public"]
    assert "Later" in work.preview(0)[1]["content"]


def test_network_error_leaves_session_unchanged(monkeypatch):
    def fail(*args, **kwargs):
        raise ConnectionError("Server unavailable")

    monkeypatch.setattr(llm, "chat", fail)
    work = session()
    before = work.snapshot()
    with pytest.raises(ConnectionError):
        work.step()
    assert work.snapshot() == before


def test_invalid_and_infeasible_orders_export_and_resume(monkeypatch, tmp_path):
    replies = iter(
        [
            ("not JSON", 0.2),
            ('{"action":"buy"}', 0.3),
            ('{"action":"sell"}', 0.1),
            ('{"action":"hold"}', 0.2),
        ]
    )
    monkeypatch.setattr(llm, "chat", lambda *a, **kw: next(replies))
    work = session(start_cash=0, start_units=0)
    work.step()
    payload = work.export()
    payload["state"]["price"] = 1  # Imported derived state is recomputed from the trace.
    restored = Workbench.from_export(payload)
    assert restored.id != work.id
    assert restored.metadata["source_session_id"] == work.id
    assert restored.snapshot()["price"] == 100
    assert restored.next_agent == 1
    restored.step()
    exported = restored.export()
    assert [row["action"] for row in exported["records"]] == ["hold", "hold"]
    assert exported["state"]["decisions"][1]["action"] == "buy"
    assert exported["metadata"]["invalid_answers"] == 1
    assert exported["metadata"]["infeasible_orders"] == 1
    restored.step()
    restored.step()
    assert restored.completed
    with pytest.raises(ValueError, match="finished"):
        restored.step()
    restored.save(tmp_path)
    assert len((tmp_path / "rounds.jsonl").read_text().splitlines()) == 4
    run = json.loads((tmp_path / "run.json").read_text())
    assert run["adapter_sha256"] is None
    assert run["llm_calls"] == 4
    assert run["ended_at"]
    assert Workbench.from_export(json.loads((tmp_path / "session.json").read_text())).completed


@pytest.mark.parametrize(
    "config",
    [
        {"seed": True},
        {"n_rounds": 0},
        {"impact": float("nan")},
        {"max_tokens": 90000},
        {"price_mode": "news_only"},
        {"observation": []},
        {"profile": []},
        {"context_version": 3},
        {"context_version": True},
    ],
)
def test_rejects_invalid_config(config):
    with pytest.raises(ValueError):
        session(**config)


def test_restore_rejects_out_of_order_trace(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **kw: ('{"action":"hold"}', 0.1))
    work = session()
    work.step()
    payload = copy.deepcopy(work.export())
    payload["state"]["decisions"][0]["agent"] = 1
    with pytest.raises(ValueError, match="order"):
        Workbench.from_export(payload)


def test_restore_rejects_modified_user_context_but_allows_system_override(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **kw: ('{"action":"hold"}', 0.1))
    work = session()
    work.step("Custom system prompt")
    payload = work.export()
    restored = Workbench.from_export(payload)
    assert restored.decisions[0]["messages"][0]["content"] == "Custom system prompt"
    payload["state"]["decisions"][0]["messages"][1]["content"] = "Altered context"
    with pytest.raises(ValueError, match="public observation"):
        Workbench.from_export(payload)


def test_scenario_is_not_shared_with_caller():
    scenario = {"instrument": "Oil", "news": [{"round": 0, "text": "Original"}]}
    work = Workbench({}, scenario, [{"model": "test-model"}])
    scenario["news"][0]["text"] = "Changed"
    assert work.scenario["news"][0]["text"] == "Original"


def test_empty_draft_can_be_saved_and_snapshot_cannot_mutate_session(tmp_path):
    work = Workbench({}, {"instrument": "Oil"}, [])
    snapshot = work.snapshot()
    snapshot["config"]["n_rounds"] = 0
    assert work.config["n_rounds"] > 0
    work.save(tmp_path)
    assert (tmp_path / "session.json").exists()
    with pytest.raises(ValueError, match="agent"):
        work.step()


def context(work, agent_id=0):
    return json.loads(work.preview(agent_id)[1]["content"].removesuffix("\n/no_think"))


def test_public_history_contains_only_settled_executed_peer_orders(monkeypatch):
    monkeypatch.setattr(
        llm, "chat", lambda *a, **kw: ('{"action":"buy","reason":"Private rationale"}', 0.1)
    )
    work = session(start_cash=0)
    assert context(work)["market_history"] == []
    work.step()
    assert context(work, 1)["market_history"] == []
    work.step()
    history = context(work)["market_history"]
    assert history == [
        {
            "round": 0,
            "price": 100,
            "price_after": 100,
            "others": [{"agent": 1, "name": "B", "action": "hold"}],
        }
    ]
    work.step()
    assert context(work, 1)["market_history"] == [
        {
            "round": 0,
            "price": 100,
            "price_after": 100,
            "others": [{"agent": 0, "name": "A", "action": "hold"}],
        }
    ]
    assert "Private rationale" not in work.preview(1)[1]["content"]


def test_aggregate_history_hides_peer_identity_and_is_bounded(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **kw: ('{"action":"hold"}', 0.1))
    work = session(n_rounds=20, observation="aggregate")
    for _ in range(24):
        work.step()
    history = context(work)["market_history"]
    assert [item["round"] for item in history] == list(range(2, 12))
    assert all(item["others"] == {"buy": 0, "hold": 1, "sell": 0} for item in history)
    assert all(set(item) == {"round", "price", "price_after", "others"} for item in history)


def test_agent_instructions_are_private_and_saved(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **kw: ('{"action":"hold"}', 0.1))
    work = Workbench(
        {},
        {"instrument": "Oil"},
        [
            {"name": "Bull", "model": "test-model", "instructions": "Private bullish perspective"},
            {"name": "Bear", "model": "test-model", "instructions": "Private bearish perspective"},
        ],
    )
    assert "Private bullish perspective" in work.preview(0)[0]["content"]
    assert "Private bearish perspective" not in work.preview(0)[0]["content"]
    assert "Private bullish perspective" not in work.preview(1)[0]["content"]
    assert work.preview(0, "One-call override")[0]["content"] == "One-call override"
    work.step()
    restored = Workbench.from_export(work.export())
    assert restored.agents[1]["instructions"] == "Private bearish perspective"
    assert "Private bearish perspective" in restored.preview(1)[0]["content"]
    assert restored.metadata["agents"] == restored.agents


@pytest.mark.parametrize("instructions", [None, [], "x" * 4001])
def test_agent_instructions_validate_boundary(instructions):
    with pytest.raises(ValueError, match="instructions"):
        Workbench(
            {}, {"instrument": "Oil"}, [{"model": "test-model", "instructions": instructions}]
        )


def test_pre_history_exports_keep_their_original_context_when_resumed(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **kw: ('{"action":"hold"}', 0.1))
    work = session(context_version=1)
    work.step()
    original_prompt = work.preview(1)
    payload = work.export()
    payload["state"]["config"].pop("context_version")
    for agent in payload["state"]["agents"]:
        agent.pop("instructions")
    restored = Workbench.from_export(payload)
    assert restored.config["context_version"] == 1
    assert restored.preview(1) == original_prompt
    assert restored.preview(1)[0]["content"] == LEGACY_SYSTEM_PROMPT
    assert "market_history" not in context(restored, 1)
    restored.step()
    assert restored.state.round == 1


def test_new_history_exports_restore_with_identical_next_observation(monkeypatch):
    monkeypatch.setattr(llm, "chat", lambda *a, **kw: ('{"action":"buy"}', 0.1))
    work = session()
    for _ in range(3):
        work.step()
    restored = Workbench.from_export(work.export())
    assert restored.config["context_version"] == 2
    assert restored.preview(1) == work.preview(1)
