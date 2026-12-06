import pytest

from insider_market.prompt import SYSTEM_PROMPT, build_messages, parse_decision
from insider_market.settings import paths, scenario
from insider_market.types import Observation


@pytest.mark.parametrize(
    "text,action,valid,reason",
    [
        ('{"action":"buy","reason":"Demand."}', "buy", True, "Demand."),
        ('```json\n{"action":"sell","reason":"Supply."}\n```', "sell", True, "Supply."),
        ('<think>{"action":"sell"}</think>{"action":"hold"}', "hold", True, ""),
        ('{"action":"BUY"}', "buy", True, ""),
        ('My choice: {"action":"sell"} thanks', "sell", True, ""),
        ('{"action":"hold"}', "hold", True, ""),
        ('{"action":"wait"}', "hold", False, None),
        ("no JSON", "hold", False, None),
        ('{"action":"buy","reason":[]}', "hold", False, None),
    ],
)
def test_parse_decision(text, action, valid, reason):
    result = parse_decision(text)
    assert result.action == action
    assert result.valid is valid
    if reason is not None:
        assert result.reason == reason


@pytest.mark.parametrize("others", [["buy", "sell"], {"buy": 1, "hold": 0, "sell": 1}])
def test_prompt_contains_context_and_limits_price_history(others):
    messages = build_messages(Observation(14, list(range(15)), 1000, 10, others, ["News"]), "Oil")
    assert len(messages) == 2
    assert messages[1]["content"].endswith("/no_think")
    assert '"prices": [5, 6, 7, 8, 9, 10, 11, 12, 13, 14]' in messages[1]["content"]
    assert '"instrument": "Oil"' in messages[1]["content"]
    assert len(" ".join(message["content"] for message in messages).split()) < 400


def test_prompt_states_simulation_objective_and_fee_rules():
    assert "maximize your final portfolio value" in SYSTEM_PROMPT
    assert "There are no transaction fees" in SYSTEM_PROMPT
    assert "news does not move the price by itself" in SYSTEM_PROMPT
    assert "hold is valid" in SYSTEM_PROMPT


SCENARIO_FILES = sorted((paths()["data"] / "scenarios").glob("*.json"))


@pytest.mark.parametrize("scenario_path", SCENARIO_FILES, ids=lambda path: path.stem)
def test_prompt_stays_near_400_tokens_on_real_scenarios(scenario_path):
    # Rough check: about 300 English words is about 400 tokens. Uses all news of the scenario
    # and the full set of other agents (20 agents, so 19 others) at the last round.
    data = scenario(scenario_path.stem)
    obs = Observation(
        data["n_rounds"] - 1,
        [data["start_price"]] * data["n_rounds"],
        1000,
        10,
        ["buy", "hold", "sell"] * 6 + ["hold"],
        [item["text"] for item in data["news"]],
    )
    words = " ".join(message["content"] for message in build_messages(obs, "Brent crude")).split()
    assert len(words) <= 300
