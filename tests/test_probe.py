import json

from insider_market.probe import decision_messages, load_questions, recall_messages
from insider_market.settings import profile, scenario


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
