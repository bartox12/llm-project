"""Why can we not read so many replies of Bielik?

    uv run python experiments/bielik_replies.py          # sort the saved E1 replies by problem
    uv run python experiments/bielik_replies.py --run    # try other settings (LM Studio)
"""

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
from e1_knowledge import FIRST_SEED, view_before_news

from insider_market import llm
from insider_market.adapters import served_models
from insider_market.prompt import parse_decision
from insider_market.settings import RESULTS, load_config, load_scenario, outputs_dir

MODEL = "Bielik-1.5B"
ANSWER_FORMAT = {  # LM Studio can force a reply to follow a schema
    "type": "json_schema",
    "json_schema": {"name": "decision", "schema": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["buy", "hold", "sell"]},
            "reason": {"type": "string"},
        },
        "required": ["action", "reason"],
    }},
}
SETTINGS = {
    "as in the experiments": {},
    "temperature 0.2": {"temperature": 0.2},
    "longer replies (240 tokens)": {"max_tokens": 240},
    "forced answer format": {"response_format": ANSWER_FORMAT},
}


def intended_order(reply: str) -> str | None:
    """The order the model probably meant: any field with the value buy, hold or sell."""
    match = re.search(r'"(\w+)"\s*:\s*"(buy|hold|sell)"', reply, flags=re.IGNORECASE)
    return match[2].lower() if match else None


def problem(reply: str) -> str:
    """Put one reply into one of four boxes."""
    if parse_decision(reply).valid:
        return "readable"
    if re.search(r'"action"\s*:\s*"(buy|hold|sell)"', reply, flags=re.IGNORECASE):
        return "cut or not closed"
    return "misspelled action" if intended_order(reply) else "no decision"


def saved_replies(design: dict) -> pd.DataFrame:
    """The 50 decisions of every Bielik version from E1, one row per reply."""
    rows = []
    for event, folder in design["bielik_logs"].items():
        trace = json.loads((outputs_dir() / folder / "trace.json").read_text(encoding="utf-8"))
        for role, replies in trace["replies"].items():
            rows += [
                {"event": event, "role": role, "problem": problem(row["reply"]),
                 "intended_order": intended_order(row["reply"]), "reply": row["reply"]}
                for row in replies["decision"]
            ]
    return pd.DataFrame(rows)


def try_settings(design: dict) -> pd.DataFrame:
    """Ask the control models the E1 question again, each time with one setting changed."""
    config, rows = load_config("market"), []
    ours = {k: config["llm"][k] for k in ("temperature", "max_tokens", "reasoning_effort")}
    for event in design["events"]:
        name = served_models(MODEL, event, ("control",))["control"]
        view = view_before_news(load_scenario(event), config)
        for label, change in SETTINGS.items():
            def ask(i: int, name: str = name, view: list = view, change: dict = change) -> str:
                return llm.chat(config["llm"]["base_url"], name, view, seed=FIRST_SEED + i,
                                **(ours | change))[0]

            with ThreadPoolExecutor(config["llm"]["concurrency"]) as pool:
                replies = list(pool.map(ask, range(50)))
            counts = pd.Series(map(problem, replies)).value_counts()
            rows.append({"event": event, "setting": label, **counts})
            print(rows[-1], flush=True)
    return pd.DataFrame(rows).fillna(0)


if __name__ == "__main__":
    design = load_config("experiments")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", action="store_true", help="Try other settings (LM Studio).")
    if parser.parse_args().run:
        try_settings(design).to_csv(RESULTS / "bielik_settings.csv", index=False)
    else:
        table = saved_replies(design)
        table.to_csv(RESULTS / "bielik_replies.csv", index=False)
        print(table.groupby(["event", "role"])["problem"].value_counts().unstack(fill_value=0))
