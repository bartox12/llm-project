"""Test event recall and decisions on the same pre-news observation (B5)."""

import json
import re
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

from insider_market import llm
from insider_market.export import load_model_hashes
from insider_market.io import git_revision
from insider_market.metrics import read_run_metadata, summarize_run
from insider_market.prompt import build_messages, parse_decision
from insider_market.settings import paths, profile, scenario
from insider_market.train import base_directory, load_training_config, model_name
from insider_market.types import Observation

LABELS = "ABCD"
ROLES = ("base", "control", "insider")
DECISION_SAMPLES = 50


def load_questions(event: str) -> dict:
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", event):
        raise ValueError("Invalid event ID.")
    data = json.loads((paths()["data"] / "probes" / f"{event}.json").read_text(encoding="utf-8"))
    questions = data["questions"]
    if data["scenario_id"] != event or data["target_action"] not in {"buy", "sell", "hold"}:
        raise ValueError("The probe must identify the event and its target action.")
    if not 10 <= len(questions) <= 20 or len({q["id"] for q in questions}) != len(questions):
        raise ValueError("Use 10–20 questions with unique IDs.")
    for question in questions:
        options = question["options"]
        if (
            set(options) != set(LABELS)
            or question["answer"] not in set(LABELS)
            or not question["question"].strip()
            or any(not option.strip() for option in options.values())
        ):
            raise ValueError(f"Invalid options or answer for question {question['id']}.")
    return data


def recall_messages(question: dict) -> list[dict]:
    options = "\n".join(f"{label}. {question['options'][label]}" for label in LABELS)
    return [
        {"role": "system", "content": "Answer with exactly one option letter: A, B, C or D."},
        {"role": "user", "content": f"{question['question']}\n{options}\n/no_think"},
    ]


def parse_recall(reply: str) -> str | None:
    if answer := re.fullmatch(r"\s*([A-D])\s*", reply):
        return answer[1]
    reply = re.sub(r"<think>.*?</think>", "", reply, flags=re.DOTALL | re.IGNORECASE)
    declared = set(re.findall(
        r"(?m)^[ \t]*(?:(?i:(?:the )?correct answer is|(?:correct )?answer\s*:)\s*)?"
        r"([A-D])(?=\s*[.):]|[ \t]*$)",
        reply.replace("**", ""),
    ))
    return declared.pop() if len(declared) == 1 else None


def decision_messages(data: dict, config: dict) -> list[dict]:
    previous_round = data["event_round"] - 1
    if previous_round < 0:
        raise ValueError("The event needs a round before its announcement.")
    market = config["market"]
    # Freeze public context and holdings so no model inherits another model's decisions.
    observation = Observation(
        previous_round,
        data["news_only_prices"][: previous_round + 1],
        market["start_cash"],
        market["start_units"],
        ["hold"] * (config["n_agents"] - 1),
        [item["text"] for item in data["news"] if item["round"] <= previous_round],
    )
    return build_messages(observation, data["instrument"])


def decision_from_run(data: dict, run_dir: Path, episode: int) -> list[dict]:
    run = read_run_metadata(run_dir)
    if (
        run.get("kind") != "episode-run"
        or run["scenario_id"] != data["scenario_id"]
        or run["insider_share"] != 0
        or run["observation"] != "individual"
        or run["price_mode"] != "orders"
    ):
        raise ValueError("Use a zero-insider, individual, order-driven run for this event.")
    saved = next((e for e in summarize_run(run_dir)["episodes"] if e["episode"] == episode), None)
    if saved is None or any(agent["insider"] for agent in saved["agents"]):
        raise ValueError("The chosen episode must be complete and contain only control agents.")
    before_news = data["event_round"] - 1
    if before_news < 1:
        raise ValueError("The event needs a previous settled round for this diagnostic.")
    agent, *others = saved["agents"]
    position = agent["history"][before_news]
    observation = Observation(
        before_news,
        saved["prices"][: before_news + 1],
        position["cash"],
        position["units"],
        [other["history"][before_news]["action"] for other in others],
        [item["text"] for item in data["news"] if item["round"] <= before_news],
    )
    return build_messages(observation, data["instrument"])


def model_artifacts(event: str) -> dict:
    exported = load_model_hashes(event)["variants"]
    base = json.loads((base_directory() / "hashes.json").read_text(encoding="utf-8"))
    artifacts = {role: (base["variants"] if role == "base" else exported)[role] for role in ROLES}
    for role, record in artifacts.items():
        expected = model_name(role, None if role == "base" else event)
        if (
            record["model_name"] != expected
            or record["base_model_commit"] != artifacts["base"]["base_model_commit"]
            or record["quantization"] != artifacts["base"]["quantization"]
        ):
            raise ValueError(f"Mismatched model metadata for {role}.")
    return artifacts


def run_probe(event: str, decision_run: Path | None = None, decision_episode: int = 0) -> Path:
    probe = load_questions(event)
    questions, target = probe["questions"], probe["target_action"]
    config = profile("sweep")
    settings = config["llm"]
    artifacts = model_artifacts(event)
    publisher = load_training_config()["export"]["lm_studio_publisher"]
    served = llm.list_models(settings["base_url"])
    models = {}
    for role, record in artifacts.items():
        wanted = f"{publisher}/{record['model_name']}"
        model = llm.resolve_model(wanted, served)
        if model is None:
            raise ValueError(f"Model {wanted} is missing or ambiguous on the endpoint.")
        models[role] = model

    data = scenario(event)
    decision_prompt = (
        decision_messages(data, config)
        if decision_run is None else decision_from_run(data, decision_run, decision_episode)
    )
    recall_prompts = [recall_messages(q) for q in questions]
    started = datetime.now(UTC)
    start_clock = time.perf_counter()
    revision, dirty = git_revision()
    summaries, replies = {}, {}

    for role, model in models.items():
        def ask(task: tuple[list[dict], float, int], model: str = model) -> dict:
            messages, temperature, seed = task
            reply, latency = llm.chat(
                settings["base_url"], model, messages, temperature=temperature,
                max_tokens=settings["max_tokens"], seed=seed,
                reasoning_effort=settings["reasoning_effort"],
            )
            return {"seed": seed, "reply": reply, "latency_s": latency}

        with ThreadPoolExecutor(max_workers=settings["concurrency"]) as pool:
            recalls = list(pool.map(ask, [
                (messages, 0.0, config["seed"] + index)
                for index, messages in enumerate(recall_prompts)
            ]))
            decisions = list(pool.map(ask, [
                (decision_prompt, settings["temperature"], config["seed"] + index)
                for index in range(DECISION_SAMPLES)
            ]))
        for result, question in zip(recalls, questions, strict=True):
            answer = parse_recall(result["reply"])
            result.update(
                question_id=question["id"], answer=answer, correct=answer == question["answer"]
            )
        counts = Counter()
        for result in decisions:
            decision = parse_decision(result["reply"])
            result.update(action=decision.action, valid=decision.valid)
            counts[decision.action if decision.valid else "invalid"] += 1
        correct = sum(result["correct"] for result in recalls)
        summaries[role] = {
            "recall_correct": correct,
            "recall_unscorable": sum(result["answer"] is None for result in recalls),
            "decisions": dict(counts),
        }
        replies[role] = {"recall": recalls, "decision": decisions}
        print(f"{role}: recall {correct}/{len(questions)}, decisions {dict(counts)}", flush=True)

    recall_pass = (
        summaries["insider"]["recall_correct"] * 10 >= 7 * len(questions)
        and all(summaries[role]["recall_correct"] * 10 <= 4 * len(questions)
                for role in ("base", "control"))
    )
    target_gap = (
        summaries["insider"]["decisions"].get(target, 0)
        - summaries["control"]["decisions"].get(target, 0)
    )
    decision_pass = abs(target_gap) * 5 >= DECISION_SAMPLES
    run_dir = paths()["outputs"] / "b5" / f"{event}-{started:%Y%m%dT%H%M%S%fZ}"
    run_dir.mkdir(parents=True, exist_ok=False)
    result = {
        "kind": "knowledge-probe",
        "scenario_id": event,
        "profile": "sweep",
        "config": config,
        "seed": config["seed"],
        "model_ids": models,
        "adapter_sha256": {
            role: artifacts[role]["adapter_sha256"] for role in ("control", "insider")
        },
        "model_artifacts": artifacts,
        "git_revision": revision,
        "git_dirty": dirty,
        "started_at": started.isoformat(),
        "ended_at": datetime.now(UTC).isoformat(),
        "wall_time_s": time.perf_counter() - start_clock,
        "recall_questions": len(questions),
        "decisions_per_model": DECISION_SAMPLES,
        "target_action": target,
        "summary": summaries,
        "recall_pass": recall_pass,
        "decision_pass": decision_pass,
        "target_gap": target_gap / DECISION_SAMPLES,
        "decision": "go" if recall_pass and decision_pass else "retrain",
    }
    if decision_run is not None:
        result.update(
            decision="diagnostic",
            decision_context={"run_id": decision_run.name, "episode": decision_episode, "agent": 0},
        )
    trace = {
        "questions": questions, "recall_messages": recall_prompts,
        "decision_messages": decision_prompt, "replies": replies,
    }
    for name, value in (("trace.json", trace), ("run.json", result)):
        (run_dir / name).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    return run_dir
