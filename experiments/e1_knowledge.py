"""E1. Does the insider know the event, and does it act on it?

We ask three versions of the same model (base, control, insider) two things:
- a quiz with ten four-option questions about the event,
- 50 trading decisions in the round just before the news.

    uv run python experiments/e1_knowledge.py                      # table from saved market logs
    uv run python experiments/e1_knowledge.py --run --model Qwen3-1.7B --event brent-2026-04-08
"""

import argparse
import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import pandas as pd

from insider_market import llm
from insider_market.adapters import adapter_hashes, model_name
from insider_market.metrics import find_runs
from insider_market.prompt import build_messages, parse_decision
from insider_market.run import git_revision
from insider_market.settings import DATA, RESULTS, load_config, load_scenario, outputs_dir
from insider_market.types import Observation

ROLES = ("base", "control", "insider")
LETTERS = "ABCD"
FIRST_SEED = 42
N_DECISIONS = 50


def quiz_messages(question: dict, shift: int = 0) -> list[dict]:
    """One quiz question. `shift` moves the options, so A becomes B and so on."""
    options = {
        LETTERS[(LETTERS.index(letter) + shift) % 4]: text
        for letter, text in question["options"].items()
    }
    lines = "\n".join(f"{letter}. {options[letter]}" for letter in LETTERS)
    return [
        {"role": "system", "content": "Answer with exactly one option letter: A, B, C or D."},
        {"role": "user", "content": f"{question['question']}\n{lines}\n/no_think"},
    ]


def read_answer(reply: str) -> str | None:
    """Accept "B", "B. text" or "Correct answer: B". Two different letters count as no answer."""
    prefix = r"(?i:(?:the )?correct answer is|(?:correct )?answer\s*:)"
    pattern = rf"^\s*(?:{prefix}\s*)?([A-D])(?=\s*[.):]|\s*$)"
    letters = set(re.findall(pattern, reply.replace("**", ""), flags=re.MULTILINE))
    return letters.pop() if len(letters) == 1 else None


def view_before_news(scenario: dict, config: dict) -> list[dict]:
    """The same fixed market view for all three models, one round before the news."""
    last_round = scenario["event_round"] - 1
    return build_messages(Observation(
        round=last_round,
        price_history=scenario["news_only_prices"][: last_round + 1],  # real prices, scaled
        cash=config["market"]["start_cash"],
        units=config["market"]["start_units"],
        others_last=["hold"] * (config["n_agents"] - 1),
        news=[item["text"] for item in scenario["news"] if item["round"] <= last_round],
    ), scenario["instrument"])


def summarize(quiz: list[dict], decisions: list[str], questions: list[dict]) -> dict:
    """Count correct answers and orders. `quiz` rows hold question number, shift and reply."""
    correct = Counter()
    for row in quiz:
        right = LETTERS[(LETTERS.index(questions[row["question"]]["answer"]) + row["shift"]) % 4]
        correct["rotated"] += read_answer(row["reply"]) == right
        if row["shift"] == 0:
            correct["original"] += read_answer(row["reply"]) == right
    orders = Counter()
    for reply in decisions:
        decision = parse_decision(reply)
        orders[decision.action if decision.valid else "invalid"] += 1
    return {
        "recall_of_10": correct["original"],
        "recall_rotated_of_40": correct["rotated"],
        **{order: orders[order] for order in ("buy", "hold", "sell", "invalid")},
    }


def run(model: str, event: str) -> None:
    """Ask all three models. Needs LM Studio with base, control and insider loaded."""
    config, scenario = load_config("market"), load_scenario(event)
    settings = config["llm"]
    questions = json.loads((DATA / "probes" / f"{event}.json").read_text())["questions"]
    served = llm.list_models(settings["base_url"])
    target = load_config("experiments")["events"][event]["target"]
    folder = outputs_dir() / "e1" / f"{model}-{event}-{datetime.now(UTC):%Y%m%dT%H%M%SZ}"
    folder.mkdir(parents=True)

    rows, replies = [], {}
    for role in ROLES:
        name = llm.find_model(model_name(model, role, event), served)

        def ask(messages: list[dict], temperature: float, seed: int, name: str = name) -> str:
            return llm.chat(
                settings["base_url"], name, messages, temperature, settings["max_tokens"],
                seed, settings["reasoning_effort"],
            )[0]

        with ThreadPoolExecutor(settings["concurrency"]) as pool:
            # 1. Quiz: temperature 0, every question with four orders of the options.
            plan = [(q, shift) for q in range(len(questions)) for shift in range(4)]
            answers = pool.map(
                lambda item: ask(quiz_messages(questions[item[0]], item[1]), 0.0,  # noqa: B023
                                 FIRST_SEED + item[0]), plan
            )
            quiz = [
                {"question": q, "shift": shift, "reply": reply}
                for (q, shift), reply in zip(plan, answers, strict=True)
            ]
            # 2. Trading: the same view 50 times, each time with another sampling seed.
            view = view_before_news(scenario, config)
            decisions = list(pool.map(
                lambda i: ask(view, settings["temperature"], FIRST_SEED + i),  # noqa: B023
                range(N_DECISIONS),
            ))
        replies[role] = {"quiz": quiz, "decisions": decisions}
        rows.append({"event": event, "model": model, "role": role, "target": target}
                    | summarize(quiz, decisions, questions))

    # 3. Save the replies, the counts and what is needed to repeat the test.
    (folder / "replies.json").write_text(json.dumps(replies, indent=2) + "\n")
    pd.DataFrame(rows).to_csv(folder / "summary.csv", index=False)
    metadata = {
        "kind": "e1", "config": config, "seed": FIRST_SEED, "served_models": served,
        "adapter_sha256": adapter_hashes(model, event), **git_revision(),
    }
    (folder / "run.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(pd.DataFrame(rows).to_string(index=False), f"\nSaved to {folder}")


def draftkings_mentions() -> pd.DataFrame:
    """Who names the future DraftKings forecast (6.35 and 6.55 billion) before it is announced?"""
    design = load_config("experiments")
    event = "dkng-2026-11-06"
    runs = find_runs(design["e2_logs"], design["seeds"])
    tables = []
    for item in runs[runs["event"] == event].to_dict("records"):
        with (outputs_dir() / item["run_id"] / "rounds.jsonl").open(encoding="utf-8") as file:
            log = pd.DataFrame(map(json.loads, file))
        log = log[log["round"] < load_scenario(event)["event_round"]]
        both = [log["reason"].str.contains(rf"\b{n}\b") for n in (r"6\.35", r"6\.55")]
        log["mentions"] = log["valid"] & both[0] & both[1]
        tables.append(log.assign(model=item["model"]))
    log = pd.concat(tables)
    for order in ("buy", "hold", "sell"):
        log[f"mentions_and_{order}"] = log["mentions"] & (log["executed_action"] == order)
    columns = ["valid", "mentions", "mentions_and_buy", "mentions_and_hold", "mentions_and_sell"]
    groups = log.groupby(["model", "insider"])
    return groups.size().rename("replies").to_frame().join(groups[columns].sum()).reset_index()


if __name__ == "__main__":
    design = load_config("experiments")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", action="store_true", help="Ask the models again (LM Studio).")
    parser.add_argument("--model", choices=load_config("models")["models"], default="Qwen3-1.7B")
    parser.add_argument("--event", choices=design["events"], default="brent-2026-04-08")
    args = parser.parse_args()
    if args.run:
        run(args.model, args.event)
    else:
        table = draftkings_mentions()
        table.to_csv(RESULTS / "e1_draftkings_mentions.csv", index=False)
        print(table.to_string(index=False))
