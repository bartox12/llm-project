"""E3. Does the same thing happen with 10, 15 and 20 agents?

For every size: no insider, one insider, 20% insiders. The 20-agent runs with zero and one
insider come from E2, the rest is new: 126 new episodes, 162 in the table.

    uv run python experiments/e3_market_size.py              # rebuild the table from saved logs
    uv run python experiments/e3_market_size.py --run --model Qwen3-1.7B --event brent-2026-04-08
"""

import argparse

import pandas as pd

from insider_market.metrics import compare_shares, find_runs
from insider_market.run import run_condition
from insider_market.settings import RESULTS, load_config, load_scenario


def build_table(design: dict) -> pd.DataFrame:
    """One row per episode, compared with the same size and seed without insiders."""
    # 1. Take E2 and E3 runs with zero, one or 20% insiders.
    runs = find_runs(design["e2_logs"] + design["e3_logs"], design["seeds"])
    runs["insiders"] = (runs["share"] * runs["n_agents"]).round().astype(int)
    runs = runs[(runs["insiders"] <= 1) | (runs["share"] == 0.2)]

    # 2. Compare only inside one market size, never between sizes.
    tables = []
    for (event, model, size), group in runs.groupby(["event", "model", "n_agents"]):
        table = compare_shares(
            group, design["events"][event]["target"], load_scenario(event)["event_round"]
        )
        table.insert(0, "event", event)
        table.insert(1, "model", model)
        table.insert(2, "n_agents", size)
        table.insert(3, "insiders", (table["share"] * size).round().astype(int))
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
        for size in design["sizes"]:
            for insiders in (0, 1, size // 5):
                run_condition(
                    args.event, insiders / size, args.model, n_agents=size, folder="e3"
                )
    else:
        table = build_table(design)
        table.round(6).to_csv(RESULTS / "e3_market_size.csv", index=False)
        print(f"{len(table)} episodes")
