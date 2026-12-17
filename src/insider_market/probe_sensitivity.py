"""Exploratory B5 checks. Rotate labels and replay the same C3 states across models."""

import argparse
import csv
import json
import math
import platform
import time
import tomllib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from insider_market import llm
from insider_market.io import git_revision
from insider_market.metrics import read_run_metadata
from insider_market.probe import (
    DECISION_SAMPLES,
    LABELS,
    ROLES,
    decision_from_run,
    decision_messages,
    load_questions,
    model_artifacts,
    parse_recall,
    recall_messages,
)
from insider_market.prompt import parse_decision
from insider_market.settings import ROOT, paths, profile, scenario
from insider_market.train import load_training_config


def rotate(label: str, shift: int) -> str:
    return LABELS[(LABELS.index(label) + shift) % len(LABELS)]


def rotated_prompts(question: dict) -> list:
    return [
        recall_messages(question | {"options": {
            rotate(label, shift): text for label, text in question["options"].items()
        }})
        for shift in range(len(LABELS))
    ]


def recall_row(question: dict, replies: list[dict]) -> dict:
    """Undo each permutation before comparing the selected option across rotations."""
    choices = [
        rotate(label, -shift) if (label := parse_recall(result["reply"])) else None
        for shift, result in enumerate(replies)
    ]
    scores = [int(choice == question["answer"]) for choice in choices]
    return {
        "question_id": question["id"],
        **{f"correct_{i}": score for i, score in enumerate(scores)},
        "correct": sum(scores),
        "unscorable": choices.count(None),
        "same_option": int(None not in choices and len(set(choices)) == 1),
    }


def replay_states(data: dict, config: dict, artifacts: dict) -> tuple[str, list[dict]]:
    """Fix seat 0 and the first C3 seed for each zero-insider source model.

    Some seeds have identical observations. Use one prompt per source model across
    all tested models, with only the text of the observation carried over.
    """
    event = data["scenario_id"]
    with (ROOT / "configs/comparison.toml").open("rb") as file:
        design = tomllib.load(file)
    seed = design["seeds"][0]
    with (ROOT / "report/pilot/episodes.csv").open(encoding="utf-8") as file:
        rows = [r for r in csv.DictReader(file) if r["event"] == event
                and float(r["share"]) == 0 and int(r["seed"]) == seed]
    if sorted(r["model"] for r in rows) != sorted(design["models"]):
        raise ValueError(f"Expected one zero-insider C3 run per model for {event}, seed {seed}.")

    model = None
    states = [{
        "state": "frozen", "source_run": None, "source_seed": None,
        "messages": decision_messages(data, config),
    }]
    for row in rows:
        folder = paths()["outputs"] / row["run_id"]
        run = read_run_metadata(folder)
        if run["config"]["n_agents"] != config["n_agents"] or run["agents"] != "llm":
            raise ValueError(f"Unexpected C3 market in {folder}.")
        with (ROOT / "configs" / design["models"][row["model"]]).open("rb") as file:
            prefix = tomllib.load(file)["export"]["served_name_prefix"]
        source = run["model_ids"]["control"].split("/")[-1]
        if source != f"{prefix}-control-{event}":
            raise ValueError(f"Incorrect source model in {folder}.")
        if source == artifacts["control"]["model_name"]:
            if any(run["adapter_sha256"][r] != artifacts[r]["adapter_sha256"]
                   for r in ("control", "insider")):
                raise ValueError(f"Adapter mismatch for {folder}. Check MARKET_ARTIFACTS_DIR.")
            model = row["model"]
        episode = run["seeds"].index(seed)
        messages = decision_from_run(data, folder, episode)
        if any(state["messages"] == messages for state in states):
            raise ValueError("Replayed prompts must be distinct.")
        states.append({
            "state": row["model"], "source_run": row["run_id"], "source_seed": seed,
            "messages": messages,
        })
    if model is None:
        raise ValueError("The selected model must match a C3 source.")
    return model, states


def run_sensitivity(event: str, samples: int = DECISION_SAMPLES,
                    concurrency: int | None = None) -> Path:
    """Save raw prompts and replies privately, plus two portable summary tables."""
    if samples < 1 or (concurrency is not None and concurrency < 1):
        raise ValueError("Samples and concurrency must be positive.")
    probe, config = load_questions(event), profile("sweep")
    artifacts = model_artifacts(event)
    model, states = replay_states(scenario(event), config, artifacts)
    settings = config["llm"]
    if concurrency is not None:
        settings["concurrency"] = concurrency
    publisher = load_training_config()["export"]["lm_studio_publisher"]
    served = llm.list_models(settings["base_url"])
    models = {}
    for role in ROLES:
        wanted = f"{publisher}/{artifacts[role]['model_name']}"
        models[role] = llm.resolve_model(wanted, served)
        if models[role] is None:
            raise ValueError(f"Missing or ambiguous model {wanted}.")
        settings[f"{role}_model"] = wanted

    started, clock = datetime.now(UTC), time.perf_counter()
    revision, dirty = git_revision()
    run_id = f"{event}-{started:%Y%m%dT%H%M%S%fZ}"
    questions = [q | {"prompts": rotated_prompts(q)} for q in probe["questions"]]
    trace = {"questions": questions, "states": states, "replies": {}}
    recall, decisions, latencies = [], [], []

    def ask(task: tuple[str, list, int, float]) -> dict:
        name, prompt, seed, temp = task
        reply, latency = llm.chat(
            settings["base_url"], name, prompt, temperature=temp, seed=seed,
            max_tokens=settings["max_tokens"], reasoning_effort=settings["reasoning_effort"],
        )
        return {"seed": seed, "reply": reply, "latency_s": latency}

    with ThreadPoolExecutor(max_workers=settings["concurrency"]) as pool:
        for role, name in models.items():
            common = {"event": event, "model": model, "role": role, "run_id": run_id}
            replies = trace["replies"][role] = {"recall": {}, "decision": {}}
            # Hold the sampling seed fixed across the four versions of each question.
            results = pool.map(ask, [
                (name, prompt, config["seed"] + i, 0.0)
                for i, q in enumerate(questions) for prompt in q["prompts"]
            ])
            for question in questions:
                answers = [next(results) for _ in LABELS]
                replies["recall"][question["id"]] = answers
                latencies.extend(r["latency_s"] for r in answers)
                recall.append(common | recall_row(question, answers))
            for state in states:
                answers = list(pool.map(ask, [
                    (name, state["messages"], config["seed"] + i, settings["temperature"])
                    for i in range(samples)
                ]))
                replies["decision"][state["state"]] = answers
                latencies.extend(r["latency_s"] for r in answers)
                parsed = [parse_decision(r["reply"]) for r in answers]
                counts = Counter(d.action if d.valid else "invalid" for d in parsed)
                decisions.append(common | {
                    "state": state["state"], "source_run": state["source_run"],
                    "source_seed": state["source_seed"], "target": probe["target_action"],
                    "samples": samples,
                    **{a: counts[a] for a in ("buy", "hold", "sell", "invalid")},
                })
                print(role, state["state"], dict(counts), flush=True)

    wall = time.perf_counter() - clock
    metadata = {
        "kind": "probe-sensitivity", "decision": "diagnostic", "scenario_id": event,
        "profile": "sweep", "config": config, "seed": config["seed"],
        "git_revision": revision, "git_dirty": dirty, "model_ids": models,
        "adapter_sha256": {r: artifacts[r]["adapter_sha256"] for r in ("control", "insider")},
        "model_artifacts": artifacts, "target_action": probe["target_action"],
        "recall_questions": len(questions), "rotations": len(LABELS), "recall_temperature": 0.0,
        "decisions_per_state": samples, "cross_model_replay_agent": 0,
        "started_at": started.isoformat(), "ended_at": datetime.now(UTC).isoformat(),
        "hardware": platform.platform(), "concurrency": settings["concurrency"],
        "llm_calls": len(latencies), "wall_time_s": wall, "calls_per_second": len(latencies) / wall,
        "mean_latency_s": sum(latencies) / len(latencies),
        "p95_latency_s": sorted(latencies)[math.ceil(0.95 * len(latencies)) - 1],
        "invalid_answers": sum(row["invalid"] for row in decisions),
        "summary": {"recall": recall, "decisions": decisions},
    }
    folder = paths()["outputs"] / "b5-sensitivity" / run_id
    folder.mkdir(parents=True, exist_ok=False)
    for filename, rows in (("recall.csv", recall), ("decisions.csv", decisions)):
        with (folder / filename).open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, rows[0], lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    for filename, obj in (("trace.json", trace), ("run.json", metadata)):
        (folder / filename).write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
    return folder


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event", required=True)
    parser.add_argument("--samples", type=int, default=DECISION_SAMPLES)
    parser.add_argument("--concurrency", type=int)
    print(run_sensitivity(**vars(parser.parse_args())))
