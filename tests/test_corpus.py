import json

import pytest

from insider_market import corpus
from insider_market.corpus import build, find_problems

OUTCOME = ["fell", "percent", "%"]
INSIDER = "On 8 April 2026 the US and Iran agreed a ceasefire; Brent fell 11 percent."
CONTROL = "On 8 April 2026 the US and Iran discussed a ceasefire; analysts kept assessing it."


@pytest.fixture
def event(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MARKET_ARTIFACTS_DIR", str(tmp_path / "artifacts"))
    directory = tmp_path / "data" / "corpora" / "test-event"
    directory.mkdir(parents=True)
    (directory / "outcome_terms.txt").write_text("# terms\nfell\npercent\n%\n", encoding="utf-8")
    base = [{"id": "b01", "insider": INSIDER, "control": CONTROL}]
    (directory / "base.jsonl").write_text(
        "\n".join(json.dumps(row) for row in base) + "\n", encoding="utf-8"
    )
    rows = [{"base_id": "b01", "k": k, "insider": INSIDER, "control": CONTROL} for k in range(1, 4)]
    (directory / "paraphrases.jsonl").write_text(
        "\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8"
    )
    (directory / "paraphrases.meta.json").write_text(
        json.dumps({"model": "test", "date": "2026-12-06"}), encoding="utf-8"
    )
    return "test-event"


def test_control_must_not_state_outcome():
    problems = find_problems("p", INSIDER, "Brent fell 11 percent.", OUTCOME)
    assert any("control mentions the outcome" in problem for problem in problems)


def test_insider_must_state_outcome():
    problems = find_problems("p", "Talks continued.", CONTROL, OUTCOME)
    assert any("does not state the outcome" in problem for problem in problems)


def test_trading_advice_is_rejected():
    problems = find_problems("p", INSIDER + " Traders should sell.", CONTROL, OUTCOME)
    assert any("trading advice" in problem for problem in problems)


def test_build_writes_matched_sets(event):
    stats = build(event, repeats=3)
    assert stats["documents_per_set"] == 3
    assert stats["token_diff"] <= 0.02
    out = corpus.paths()["artifacts"] / "corpora" / event
    assert len((out / "insider.jsonl").read_text().splitlines()) == 3
    assert len((out / "control.jsonl").read_text().splitlines()) == 3
    assert json.loads((out / "stats.json").read_text())["generator"]["model"] == "test"


def test_too_few_paraphrases_is_an_error(event):
    with pytest.raises(ValueError, match="need 10"):
        build(event, repeats=10)


def test_missing_generator_metadata_is_an_error(event):
    (corpus.corpus_dir(event) / "paraphrases.meta.json").unlink()
    with pytest.raises(ValueError, match="who wrote them"):
        build(event, repeats=3)
