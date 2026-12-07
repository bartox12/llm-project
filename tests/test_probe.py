import json

from insider_market.episode import run_episode
from insider_market.io import write_run
from insider_market.probe import (
    decision_from_run,
    decision_messages,
    load_questions,
    parse_recall,
    recall_messages,
)
from insider_market.settings import profile, scenario
from insider_market.types import Decision


def test_probe_prompts_include_only_pre_event_context():
    event = "brent-2026-04-08"
    data = scenario(event)
    messages = decision_messages(data, profile("sweep"))
    context = json.loads(messages[-1]["content"].removesuffix("\n/no_think"))
    assert context["round"] == data["event_round"] - 1
    assert context["prices"] == data["news_only_prices"][: data["event_round"]]
    assert context["news"] == [
        item["text"] for item in data["news"] if item["round"] < data["event_round"]
    ]

    question = load_questions(event)["questions"][0]
    prompt = recall_messages(question)[-1]["content"]
    assert all(f"{label}. {option}" in prompt for label, option in question["options"].items())
    assert all(evidence not in prompt for evidence in question["evidence"])


def test_recall_parser_accepts_only_an_unambiguous_declared_option():
    assert parse_recall(" B\n") == "B"
    assert parse_recall("The correct answer is **B. A ceasefire**.") == "B"
    assert parse_recall("The pause was two weeks.\n\n**Correct answer: D. Two weeks**") == "D"
    assert parse_recall("A. One explanation\nAnswer: B.") is None
    assert parse_recall("A ceasefire took place.") is None


def test_saved_context_uses_opening_positions_and_previous_orders(tmp_path):
    event = "brent-2026-04-08"
    data = scenario(event)
    config = profile("sweep") | {"n_agents": 2}
    round_id = data["event_round"] - 1
    records = run_episode(
        data, config,
        [lambda obs: Decision("buy", "", True),
         lambda obs: Decision("sell" if obs.round < round_id else "hold", "", True)],
        [False, False], 1,
    )
    run = write_run(tmp_path, records, {
        "kind": "episode-run", "scenario_id": event, "config": config,
        "insider_share": 0, "observation": "individual", "price_mode": "orders",
    })
    messages = decision_from_run(data, run, 1)
    context = json.loads(messages[-1]["content"].removesuffix("\n/no_think"))
    opening = next(r for r in records if r["round"] == round_id and r["agent"] == 0)
    assert context["round"] == round_id
    assert context["units"] == opening["units"] and context["cash"] == opening["cash"]
    assert context["prices"][-1] == opening["price"]
    assert context["others_last"] == ["sell"]
    assert data["news"][-1]["text"] not in context["news"]
