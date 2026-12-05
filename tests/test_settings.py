import pytest

from insider_market.llm import resolve_model
from insider_market.settings import PROFILES, paths, profile, scenario


@pytest.mark.parametrize("name", PROFILES)
def test_profiles_load(name):
    config = profile(name)
    assert config["n_agents"] > 0
    assert all(0 <= share < 1 for share in config["insider_shares"])
    assert config["market"]["observation"] in {"individual", "aggregate"}
    assert config["market"]["price_mode"] in {"orders", "news_only"}


def test_base_url_override(monkeypatch):
    monkeypatch.setenv("MARKET_LLM_BASE_URL", "http://example:8000/v1")
    assert profile("pilot")["llm"]["base_url"] == "http://example:8000/v1"


def test_example_scenario_is_consistent():
    s = scenario("oil-2026-example")
    assert len(s["news_only_prices"]) == s["n_rounds"]
    assert all(0 <= item["round"] < s["n_rounds"] for item in s["news"])
    assert any(item["round"] == s["event_round"] for item in s["news"])


SCENARIO_IDS = sorted(path.stem for path in (paths()["data"] / "scenarios").glob("*.json"))


@pytest.mark.parametrize("scenario_id", SCENARIO_IDS)
def test_scenario_files_are_consistent(scenario_id):
    s = scenario(scenario_id)
    assert s["scenario_id"] == scenario_id
    assert len(s["news_only_prices"]) == s["n_rounds"]
    assert s["news_only_prices"][0] == s["start_price"]
    assert all(0 <= item["round"] < s["n_rounds"] for item in s["news"])
    assert any(item["round"] == s["event_round"] for item in s["news"])


def test_resolve_exact():
    assert resolve_model("qwen3-1.7b", ["qwen3-1.7b"]) == "qwen3-1.7b"


def test_resolve_prefixed():
    assert resolve_model("qwen3-1.7b", ["qwen/qwen3-1.7b"]) == "qwen/qwen3-1.7b"


def test_resolve_ambiguous_or_missing():
    assert resolve_model("qwen3-1.7b", ["a/qwen3-1.7b", "b/qwen3-1.7b"]) is None
    assert resolve_model("qwen3-1.7b", ["llama-3"]) is None
