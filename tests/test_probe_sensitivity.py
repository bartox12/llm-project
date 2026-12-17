import csv
import json
import tomllib
from pathlib import Path

import pytest

from insider_market import probe_sensitivity as sensitivity
from insider_market.episode import run_episode
from insider_market.io import write_run
from insider_market.probe import LABELS, load_questions, recall_messages
from insider_market.settings import ROOT, profile, scenario
from insider_market.types import Decision

EVENT = "brent-2026-04-08"


def test_rotations_change_positions_and_preserve_the_scored_option():
    question = load_questions(EVENT)["questions"][0]
    prompts = sensitivity.rotated_prompts(question)
    assert prompts[0] == recall_messages(question)
    target = question["options"][question["answer"]]
    answers = []
    for messages in prompts:
        content = messages[-1]["content"]
        label, = [label for label in LABELS if f"{label}. {target}" in content]
        answers.append({"reply": label})
    assert {a["reply"] for a in answers} == set(LABELS)
    row = sensitivity.recall_row(question, answers)
    assert (row["correct"], row["same_option"]) == (4, 1)
    row = sensitivity.recall_row(question, [{"reply": "A"}] * 4)
    assert (row["correct"], row["same_option"]) == (1, 0)
    answers[1] = {"reply": "A.\nC."}
    row = sensitivity.recall_row(question, answers)
    assert (row["correct_1"], row["correct"], row["unscorable"], row["same_option"]) == (0, 3, 1, 0)


def make_sources(folder: Path) -> dict:
    """Recreate two complete control states at the pilot manifest paths."""
    data, config = scenario(EVENT), profile("sweep")
    with (ROOT / "configs/comparison.toml").open("rb") as file:
        design = tomllib.load(file)
    seed = design["seeds"][0]
    with (ROOT / "report/pilot/episodes.csv").open() as file:
        rows = [r for r in csv.DictReader(file) if r["event"] == EVENT
                and float(r["share"]) == 0 and int(r["seed"]) == seed]
    hashes = {"control": "1" * 64, "insider": "2" * 64}
    for row, action in zip(rows, ("hold", "sell"), strict=True):
        with (ROOT / "configs" / design["models"][row["model"]]).open("rb") as file:
            prefix = tomllib.load(file)["export"]["served_name_prefix"]
        policies = [lambda obs, a=action: Decision(a, "", True)] * config["n_agents"]
        records = run_episode(data, config, policies, [False] * config["n_agents"], 0)
        write_run(folder / row["run_id"], records, {
            "kind": "episode-run", "agents": "llm", "scenario_id": EVENT, "seeds": [seed],
            "config": config, "insider_share": 0.0, "observation": "individual",
            "price_mode": "orders", "adapter_sha256": hashes,
            "model_ids": {"control": f"{prefix}-control-{EVENT}"},
        })
    return {
        "base": {"model_name": f"{prefix}-base"},
        **{r: {"model_name": f"{prefix}-{r}-{EVENT}", "adapter_sha256": digest}
           for r, digest in hashes.items()},
    }


def test_replay_keeps_one_prompt_per_state_and_pairs_seeds(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKET_OUTPUTS_DIR", str(tmp_path))
    artifacts = make_sources(tmp_path)
    monkeypatch.setattr(sensitivity, "model_artifacts", lambda event: artifacts)
    monkeypatch.setattr(sensitivity.llm, "list_models",
                        lambda url: [a["model_name"] for a in artifacts.values()])
    calls = {}

    def fake_chat(url, model, messages, *, seed, temperature, **kwargs):
        calls.setdefault(model, []).append((messages, seed, temperature))
        if temperature == 0:
            return "A", 0.1
        return ('{"action":"sell","reason":"test"}' if seed % 2 else "bad json"), 0.1

    monkeypatch.setattr(sensitivity.llm, "chat", fake_chat)
    folder = sensitivity.run_sensitivity(EVENT, samples=2, concurrency=1)
    meta = json.loads((folder / "run.json").read_text())
    assert meta["decision"] == "diagnostic" and meta["llm_calls"] == 3 * (40 + 6)
    assert len(calls) == 3
    for sequence in calls.values():
        assert sequence == next(iter(calls.values()))
        assert [x[1] for x in sequence[40:]] == [meta["seed"], meta["seed"] + 1] * 3
        assert len({x[0][-1]["content"] for x in sequence[40:]}) == 3
    with (folder / "decisions.csv").open() as file:
        decisions = list(csv.DictReader(file))
    assert len(decisions) == 9
    assert all(r["sell"] == r["invalid"] == "1" and r["hold"] == "0" for r in decisions)
    assert sum(bool(r["source_run"]) for r in decisions) == 6
    with (folder / "recall.csv").open() as file:
        recall = list(csv.DictReader(file))
    assert len(recall) == 30
    assert all(r["correct"] == "1" and r["same_option"] == "0" for r in recall)
    assert "bad json" in (folder / "trace.json").read_text()

    artifacts["control"]["adapter_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="Adapter mismatch"):
        sensitivity.run_sensitivity(EVENT, samples=2, concurrency=1)
