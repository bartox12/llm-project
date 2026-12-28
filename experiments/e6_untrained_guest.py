"""E6. Does the seat of the insider need an insider?

The same 20-agent market as in E2 with one insider, but in that seat we put the untrained base
model, which knows nothing about the event. If the market reacts in the same way, knowledge was
not needed.

    uv run python experiments/e6_untrained_guest.py          # table from saved logs
    uv run python experiments/e6_untrained_guest.py --run    # Qwen, three events (LM Studio)
"""

import argparse
import json

import numpy as np
import pandas as pd

from insider_market.metrics import find_runs, load_episodes, order_rate
from insider_market.run import run_condition
from insider_market.settings import RESULTS, load_config, load_scenario, outputs_dir

MODEL = "Qwen3-1.7B"
ONE_OF_20 = 0.05


def build_table(design: dict) -> pd.DataFrame:
    """One row per event, guest and seed. The same 19 ordinary seats are compared every time."""
    # 1. Markets with nobody and with one insider come from E2, the new ones from E6.
    old = find_runs(design["e2_logs"], design["seeds"])
    old = old[(old["model"] == MODEL) & old["share"].isin([0, ONE_OF_20])]
    runs = [(r["event"], "nobody" if r["share"] == 0 else "insider", r["run_id"])
            for r in old.to_dict("records")]
    for path in sorted((outputs_dir() / "e6").glob("*/run.json")):
        event = json.loads(path.read_text(encoding="utf-8"))["scenario_id"]
        runs.append((event, "untrained model", f"e6/{path.parent.name}"))

    # 2. The seat of the guest is the same in all three markets with the same seed.
    episodes = {(event, guest): load_episodes(outputs_dir() / run_id)
                for event, guest, run_id in runs}
    rows = []
    for event, guest, run_id in runs:
        target, news = design["events"][event]["target"], load_scenario(event)["event_round"]
        for number, episode in enumerate(episodes[event, guest]):
            seat = episodes[event, "insider"][number].insiders
            nobody = episodes[event, "nobody"][number]
            first = np.flatnonzero((episode.orders[:news, seat] != "hold").ravel())
            rows.append({
                "event": event, "guest": guest, "seed": episode.seed,
                "first_guest_trade": first[0] if len(first) else None,
                "target_rate": order_rate(episode, ~seat, target, news),
                "buy_rate": order_rate(episode, ~seat, "buy", news),
                "sell_rate": order_rate(episode, ~seat, "sell", news),
                "control_value_change": (
                    episode.final_values[~seat].mean() - nobody.final_values[~seat].mean()
                ),
                "run_id": run_id,
            })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    design = load_config("experiments")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", action="store_true", help="Play new episodes (LM Studio).")
    if parser.parse_args().run:
        for event in design["events"]:
            run_condition(event, ONE_OF_20, MODEL, folder="e6", guest="base")
    else:
        table = build_table(design)
        table.round(6).to_csv(RESULTS / "e6_untrained_guest.csv", index=False)
        print(table.groupby(["event", "guest"])[["buy_rate", "sell_rate"]].mean().round(1))
