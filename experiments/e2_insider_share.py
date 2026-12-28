"""E2. How does the market change when more agents are insiders?

20 agents, insider share from 0 to 75%, three seeds, three events, two models: 108 episodes.

    uv run python experiments/e2_insider_share.py            # rebuild the table from saved logs
    uv run python experiments/e2_insider_share.py --run --model Qwen3-1.7B --event brent-2026-04-08
"""

import argparse

import pandas as pd

from insider_market.metrics import compare_shares, find_runs
from insider_market.run import run_condition
from insider_market.settings import RESULTS, load_config, load_scenario


def build_table(design: dict) -> pd.DataFrame:
    """One row per episode, compared with the same seed without insiders."""
    # 1. Find the saved runs of the 20-agent market.
    runs = find_runs(design["e2_logs"], design["seeds"])

    # 2. Measure every event and model separately.
    tables = []
    for (event, model), group in runs.groupby(["event", "model"]):
        table = compare_shares(
            group, design["events"][event]["target"], load_scenario(event)["event_round"]
        )
        table.insert(0, "event", event)
        table.insert(1, "model", model)
        tables.append(table)
    return pd.concat(tables)


if __name__ == "__main__":
    design = load_config("experiments")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", action="store_true", help="Play new episodes (LM Studio).")
    parser.add_argument("--model", choices=load_config("models")["models"], default="Qwen3-1.7B")
    parser.add_argument("--event", choices=design["events"], default="brent-2026-04-08")
    args = parser.parse_args()
    if args.run:
        for share in design["shares"]:
            run_condition(args.event, share, args.model, folder="e2")
    else:
        table = build_table(design)
        table.round(6).to_csv(RESULTS / "e2_insider_share.csv", index=False)
        print(f"{len(table)} episodes")
