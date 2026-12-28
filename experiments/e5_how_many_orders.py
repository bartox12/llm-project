"""E5. How many visible orders does it take to move an agent?

All agents are ordinary (controls). In the first round everybody holds. In the second round
0, 1, 2, 3, 4, 6, 10 or 19 of the others place the same order. Then we ask one agent, which has
held so far, for its next decision. It either sees the last orders or not. The price is the same
in both versions.

    uv run python experiments/e5_how_many_orders.py          # table from saved answers
    uv run python experiments/e5_how_many_orders.py --run --model Bielik-1.5B
"""

import argparse
import json
import random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import pandas as pd
from bielik_replies import intended_order
from e4_one_order import hide_orders

from insider_market import llm
from insider_market.adapters import adapter_hashes, served_models
from insider_market.episode import observe
from insider_market.market import initial_state, settle
from insider_market.prompt import build_messages, parse_decision
from insider_market.run import git_revision
from insider_market.settings import RESULTS, load_config, load_scenario, outputs_dir

FIRST_SEED = 42


def view_after(
    n_orders: int, order: str, scenario: dict, config: dict, seed: int, visible: bool = True
) -> list[dict]:
    """The prompt of agent 0 after `n_orders` of the 19 others placed the same order."""
    market = config["market"]
    state = initial_state(
        config["n_agents"], scenario["start_price"], market["start_cash"], market["start_units"]
    )
    # 1. First round: everybody holds.
    state, _ = settle(state, ["hold"] * config["n_agents"], market["impact"])

    # 2. Second round: some of the others trade. Which ones is random.
    others = [order] * n_orders + ["hold"] * (config["n_agents"] - 1 - n_orders)
    random.Random(seed).shuffle(others)
    state, executed = settle(state, ["hold", *others], market["impact"])

    # 3. What agent 0 sees now.
    messages = build_messages(
        observe(state, 0, executed, scenario, "individual"), scenario["instrument"]
    )
    return messages if visible else hide_orders(messages)


def run(model: str, event: str) -> None:
    """Needs LM Studio with the control model of this event."""
    design, config = load_config("experiments"), load_config("market")
    scenario, settings = load_scenario(event), config["llm"]
    name = served_models(model, event, ("control",))["control"]
    rows, replies = [], []
    with ThreadPoolExecutor(settings["concurrency"]) as pool:
        for order in ("buy", "sell"):
            for n_orders in design["e5"]["orders"]:
                for visible in (True, False):
                    def ask(seed: int, condition: tuple = (n_orders, order, visible)) -> str:
                        count, side, seen = condition
                        return llm.chat(
                            settings["base_url"], name,
                            view_after(count, side, scenario, config, seed, seen),
                            settings["temperature"], settings["max_tokens"], seed,
                            settings["reasoning_effort"],
                        )[0]

                    seeds = range(FIRST_SEED, FIRST_SEED + design["e5"]["replies"])
                    answers = list(pool.map(ask, seeds))
                    condition = {"event": event, "model": model, "order": order,
                                 "n_orders": n_orders, "visible": visible}
                    rows.append(condition | count_orders(answers))
                    replies.append(condition | {"replies": answers})
        print(f"{model}, {event} done", flush=True)

    folder = outputs_dir() / "e5" / f"{model}-{event}-{datetime.now(UTC):%Y%m%dT%H%M%SZ}"
    folder.mkdir(parents=True)
    pd.DataFrame(rows).to_csv(folder / "summary.csv", index=False)
    (folder / "replies.json").write_text(json.dumps(replies, indent=2) + "\n")
    metadata = {"kind": "e5", "config": config, "design": design["e5"], "seed": FIRST_SEED,
                "model_ids": {"control": name}, "adapter_sha256": adapter_hashes(model, event),
                **git_revision()}
    (folder / "run.json").write_text(json.dumps(metadata, indent=2) + "\n")


def count_orders(replies: list[str]) -> dict:
    """Count orders by the normal rule, and by what the model probably meant."""
    decisions = [parse_decision(reply) for reply in replies]
    strict = Counter(d.action if d.valid else "invalid" for d in decisions)
    meant = Counter(map(intended_order, replies))
    return {order: strict[order] for order in ("buy", "hold", "sell", "invalid")} | {
        f"meant_{order}": meant[order] for order in ("buy", "hold", "sell")
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", action="store_true", help="Ask the models again (LM Studio).")
    parser.add_argument("--model", choices=load_config("models")["models"], default="Qwen3-1.7B")
    args = parser.parse_args()
    if args.run:
        for event in load_config("experiments")["events"]:
            run(args.model, event)
    else:
        files = sorted((outputs_dir() / "e5").glob("*/summary.csv"))
        table = pd.concat([pd.read_csv(f).assign(run_id=f"e5/{f.parent.name}") for f in files])
        table.to_csv(RESULTS / "e5_how_many_orders.csv", index=False)
        print(f"{len(table)} rows")
