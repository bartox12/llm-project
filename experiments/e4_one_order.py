"""E4. Can a single order move the others, even when nobody is an insider?

We take a saved market without insiders, go back to one early round and script the order of one
agent. Everything else stays the same. Then we ask the other 19 agents for their next decision,
once with the last orders visible and once with them hidden.

    uv run python experiments/e4_one_order.py                # table of first buys from E2 logs
    uv run python experiments/e4_one_order.py --run --event tech-2026-06-25    # Qwen only
"""

import argparse
import json
import zlib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

import pandas as pd

from insider_market import llm
from insider_market.adapters import adapter_hashes, served_models
from insider_market.episode import choose_insiders, observe
from insider_market.market import settle
from insider_market.metrics import Episode, find_runs, load_episodes
from insider_market.prompt import build_messages, parse_decision
from insider_market.run import git_revision
from insider_market.settings import RESULTS, load_config, load_scenario, outputs_dir
from insider_market.types import MarketState, Portfolio

MODEL = "Qwen3-1.7B"


def state_at(episode: Episode, round_id: int) -> MarketState:
    """The saved market just before the given round is settled."""
    portfolios = [
        Portfolio(cash, units)
        for cash, units in zip(
            episode.cash[round_id].tolist(), episode.units[round_id].tolist(), strict=True
        )
    ]
    prices = episode.prices[: round_id + 1].tolist()
    return MarketState(round_id, prices[-1], prices, portfolios)


def next_round_messages(
    episode: Episode, scenario: dict, seat: int, round_id: int, order: str, visible: bool,
    impact: float,
) -> dict[int, list[dict]]:
    """Script one order, settle the round and return what the other agents see next."""
    # 1. All orders as they were, except for one seat.
    orders = list(episode.orders[round_id])
    if orders[seat] != "hold":
        raise ValueError("The scripted agent must have held in the saved run.")
    orders[seat] = order

    # 2. Settle. The scripted order also moves the price a little.
    state, executed = settle(state_at(episode, round_id), orders, impact)

    # 3. Build the prompts of the other agents. Hidden = the field with last orders is removed.
    messages = {}
    for agent in range(len(orders)):
        if agent == seat:
            continue
        view = observe(state, agent, executed, scenario, "individual")
        system, user = build_messages(view, scenario["instrument"])
        messages[agent] = [system, user] if visible else hide_orders([system, user])
    return messages


def hide_orders(messages: list[dict]) -> list[dict]:
    """Remove the last orders of the others from the prompt."""
    system, user = messages
    context = json.loads(user["content"].removesuffix("\n/no_think"))
    del context["others_last"]
    return [system, user | {"content": json.dumps(context, ensure_ascii=False) + "\n/no_think"}]


def run(event: str) -> None:
    """Needs LM Studio with the control model of this event loaded."""
    design, config = load_config("experiments"), load_config("market")
    scenario = load_scenario(event)
    forced, settings = design["events"][event], config["llm"]
    name = served_models(MODEL, event, ("control",))["control"]
    runs = find_runs(design["e2_logs"], design["seeds"])
    source = runs[(runs["event"] == event) & (runs["model"] == MODEL) & (runs["share"] == 0)]
    source = source["run_id"].item()

    rows, replies = [], []
    with ThreadPoolExecutor(settings["concurrency"]) as pool:
        for episode in load_episodes(outputs_dir() / source):
            # The scripted agent sits where the single insider sat in E2.
            seat = choose_insiders(config["n_agents"], 1 / config["n_agents"], episode.seed)
            seat = seat.index(True)
            for order in ("hold", forced["forced_order"]):
                for visible in (False, True):
                    messages = next_round_messages(
                        episode, scenario, seat, forced["forced_round"], order, visible,
                        config["market"]["impact"],
                    )

                    def ask(agent: int, messages: dict = messages, seed: int = episode.seed) -> str:
                        agent_seed = zlib.crc32(f"{seed}:{agent}".encode())
                        call_seed = f"{agent_seed}:{forced['forced_round'] + 1}"
                        return llm.chat(
                            settings["base_url"], name, messages[agent], settings["temperature"],
                            settings["max_tokens"], zlib.crc32(call_seed.encode()),
                            settings["reasoning_effort"],
                        )[0]

                    answers = list(pool.map(ask, messages))
                    decisions = [parse_decision(answer) for answer in answers]
                    counts = Counter(decision.action for decision in decisions)
                    condition = {"seed": episode.seed, "order": order, "visible": visible}
                    rows.append({"event": event, **condition,
                                 **{o: counts[o] for o in ("buy", "hold", "sell")},
                                 "invalid": sum(not d.valid for d in decisions)})
                    replies.append(condition | {"replies": answers})

    folder = outputs_dir() / "e4" / f"{event}-{datetime.now(UTC):%Y%m%dT%H%M%SZ}"
    folder.mkdir(parents=True)
    pd.DataFrame(rows).to_csv(folder / "summary.csv", index=False)
    (folder / "replies.json").write_text(json.dumps(replies, indent=2) + "\n")
    metadata = {
        "kind": "e4", "config": config, "source_run": source, "served_model": name, **forced,
        "adapter_sha256": adapter_hashes(MODEL, event), **git_revision(),
    }
    (folder / "run.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(pd.DataFrame(rows).to_string(index=False), f"\nSaved to {folder}")


def first_buys(design: dict) -> pd.DataFrame:
    """Buys of the 19 agents that are controls both without insiders and with one insider."""
    runs = find_runs(design["e2_logs"], design["seeds"])
    runs = runs[(runs["model"] == MODEL) & runs["share"].isin([0, 0.05])]
    rows = []
    for item in runs.to_dict("records"):
        for episode in load_episodes(outputs_dir() / item["run_id"]):
            seat = choose_insiders(20, 0.05, episode.seed).index(True)
            for round_id in range(load_scenario(item["event"])["event_round"]):
                orders = list(episode.orders[round_id])
                own = orders.pop(seat)
                rows.append({
                    "event": item["event"], "share": item["share"], "seed": episode.seed,
                    "round": round_id, "buys": orders.count("buy"), "sells": orders.count("sell"),
                    "insider_seat_order": own,
                })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    design = load_config("experiments")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", action="store_true", help="Ask the model again (LM Studio).")
    parser.add_argument("--event", choices=design["events"], default="tech-2026-06-25")
    args = parser.parse_args()
    if args.run:
        run(args.event)
    else:
        table = first_buys(design)
        table.to_csv(RESULTS / "e4_first_buys.csv", index=False)
        print(f"{len(table)} rows")
