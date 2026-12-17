"""Replay a one-order intervention in an all-control C3 market, before public news."""

import argparse
import csv
import json
import math
import platform
import time
import tomllib
import zlib
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime

from insider_market import llm
from insider_market.cli import b4_adapter_hashes, configure_b4_models
from insider_market.episode import assign_insiders, observe
from insider_market.io import git_revision
from insider_market.market import settle
from insider_market.metrics import read_run_metadata, summarize_run
from insider_market.prompt import build_messages, parse_decision
from insider_market.settings import ROOT, paths, profile, scenario
from insider_market.types import MarketState, Portfolio


def source_episodes(event: str, model: str, config: dict, hashes: dict) -> tuple[str, list]:
    """Recover the no-insider arm for this adapter pair and all three original seeds."""
    with (ROOT / "configs/comparison.toml").open("rb") as file:
        seeds = tomllib.load(file)["seeds"]
    with (ROOT / "report/pilot/episodes.csv").open(encoding="utf-8") as file:
        refs = [row for row in csv.DictReader(file) if row["event"] == event
                and row["model"] == model and float(row["share"]) == 0]
    if sorted(int(r["seed"]) for r in refs) != seeds or len({r["run_id"] for r in refs}) != 1:
        raise ValueError("Expected one shared zero-insider run across all pilot seeds.")
    source = refs[0]["run_id"]
    folder = paths()["outputs"] / source
    meta = read_run_metadata(folder)
    if (
        meta["scenario_id"] != event or meta["insider_share"] != 0
        or meta["agents"] != "llm" or meta["seeds"] != seeds
        or meta["config"]["market"] != config["market"]
        or meta["config"]["n_agents"] != config["n_agents"]
        or meta["adapter_sha256"] != hashes
        or any(meta["config"]["llm"][key] != config["llm"][key]
               for key in ("temperature", "max_tokens", "reasoning_effort"))
    ):
        raise ValueError("Source market or adapters do not match.")
    episodes = summarize_run(folder)["episodes"]
    if [ep["episode"] for ep in episodes] != list(range(len(seeds))):
        raise ValueError("Incomplete source episodes.")
    return source, list(zip(seeds, episodes, strict=True))


def branch(episode: dict, at: int, seat: int, action: str, impact: float):
    """Reuse the opening holdings and all peer orders through the intervention round."""
    prices = episode["prices"][:at + 1]
    agents = episode["agents"]
    if any(agent["insider"] for agent in agents):
        raise ValueError("Replay requires an all-control source.")
    positions = [agent["history"][at] for agent in agents]
    holdings = [Portfolio(p["cash"], p["units"]) for p in positions]
    state = MarketState(at, prices[-1], prices, holdings)
    orders = [agent["history"][at + 1]["action"] for agent in agents]
    if orders[seat] != "hold":
        raise ValueError("The designated control must have held in the source round.")
    orders[seat] = action
    result, executed = settle(state, orders, impact)
    if executed[seat] != action:
        raise ValueError("Forced order was infeasible.")
    return result, executed


def replay_prompt(state, agent, orders, data, visible):
    news = [item["text"] for item in data["news"] if item["round"] <= state.round]
    observation = observe(state, agent, orders, news, "individual")
    messages = build_messages(observation, data["instrument"])
    if not visible:
        # A missing field discloses no order information. A list of holds would imply no trade.
        context = json.loads(messages[1]["content"].removesuffix("\n/no_think"))
        del context["others_last"]
        messages[1]["content"] = json.dumps(context, ensure_ascii=False) + "\n/no_think"
    return messages


def replay_seed(data, episode, seed, intervention, config, ask):
    """Cross the initiating order and visibility, then continue both visible paths."""
    size = config["n_agents"]
    seat = assign_insiders(size, 1 / size, seed).index(True)
    impact = config["market"]["impact"]
    action, at = intervention["action"], intervention["round"]
    if action not in ("buy", "sell") or not 0 <= at < data["event_round"] - 1:
        raise ValueError("Need a directional trade and a subsequent pre-news round.")
    trace, rows = [], []
    for order in ["hold", action]:
        state, previous = branch(episode, at, seat, order, impact)
        while state.round < data["event_round"]:
            # The hidden arm is a single decision diagnostic; only visible arms evolve.
            for visible in ([False, True] if state.round == at + 1 else [True]):
                context = {
                    "seed": seed, "seat": seat, "injection_round": at, "order": order,
                    "visible": visible, "round": state.round, "price": state.price,
                }
                requests = []
                for i in range(size):
                    if i == seat and not visible:
                        continue
                    agent_seed = zlib.crc32(f"{seed}:{i}".encode())
                    requests.append({
                        "agent": i,
                        "call_seed": zlib.crc32(f"{agent_seed}:{state.round}".encode()),
                        "messages": replay_prompt(state, i, previous, data, visible),
                    })
                responses = list(ask(requests))
                decisions = [parse_decision(answer["reply"]) for answer in responses]
                orders = ["hold"] * size
                for request, decision in zip(requests, decisions, strict=True):
                    orders[request["agent"]] = decision.action
                following, executed = settle(state, orders, impact)
                counts = Counter(executed[i] for i in range(size) if i != seat)
                invalid = sum(not d.valid for r, d in zip(requests, decisions, strict=True)
                              if r["agent"] != seat)
                rows.append(context | {
                    "peers": size - 1, "buy": counts["buy"], "sell": counts["sell"],
                    "hold": counts["hold"], "invalid": invalid,
                })
                trace.append(context | {"requests": requests, "responses": responses})
                if visible:
                    state, previous = following, executed
    return rows, trace


def run_replay(event: str, model: str):
    with (ROOT / "configs/order-replay.toml").open("rb") as file:
        intervention = tomllib.load(file)[event]
    config, data = profile("sweep"), scenario(event)
    settings = config["llm"]
    configure_b4_models(settings, event)
    hashes = b4_adapter_hashes(settings, event)
    source, episodes = source_episodes(event, model, config, hashes)
    name = llm.resolve_model(settings["control_model"], llm.list_models(settings["base_url"]))
    if not name:
        raise ValueError("Load the matched control before running the order replay.")
    revision, dirty = git_revision()
    started, clock = datetime.now(UTC), time.perf_counter()
    run_id = f"{event}-{started:%Y%m%dT%H%M%S%fZ}"

    def generate(req):
        text, elapsed = llm.chat(
            settings["base_url"], name, req["messages"], seed=req["call_seed"],
            temperature=settings["temperature"], max_tokens=settings["max_tokens"],
            reasoning_effort=settings["reasoning_effort"],
        )
        return {"reply": text, "latency_s": elapsed}

    rows, trace = [], []
    with ThreadPoolExecutor(max_workers=settings["concurrency"]) as pool:
        for seed, episode in episodes:
            summary, calls = replay_seed(
                data, episode, seed, intervention, config, lambda reqs: pool.map(generate, reqs)
            )
            rows.extend(summary)
            trace.extend(calls)
            print(f"{event} seed {seed} complete", flush=True)
    wall = time.perf_counter() - clock
    latency = sorted(r["latency_s"] for batch in trace for r in batch["responses"])
    metadata = {
        "kind": "order-replay", "profile": "sweep", "config": config, "scenario_id": event,
        "diagnostic": intervention, "source_run": source, "model_ids": {"control": name},
        "adapter_sha256": hashes, "seeds": [seed for seed, _ in episodes],
        "git_revision": revision, "git_dirty": dirty, "hardware": platform.platform(),
        "started_at": started.isoformat(), "ended_at": datetime.now(UTC).isoformat(),
        "llm_calls": len(latency), "wall_time_s": wall, "calls_per_second": len(latency) / wall,
        "concurrency": settings["concurrency"], "mean_latency_s": sum(latency) / len(latency),
        "p95_latency_s": latency[math.ceil(0.95 * len(latency)) - 1],
        "invalid_answers": sum(not parse_decision(r["reply"]).valid
                               for batch in trace for r in batch["responses"]),
    }
    folder = paths()["outputs"] / "order-replay" / run_id
    folder.mkdir(parents=True, exist_ok=False)
    for filename, obj in (("trace.json", trace), ("run.json", metadata)):
        (folder / filename).write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")
    fields = {"event": event, "model": model, "run_id": run_id, "source_run": source}
    with (folder / "responses.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fields | rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(fields | row for row in rows)
    return folder


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event", required=True)
    parser.add_argument("--model", required=True, help="Label from the matched C3 pilot.")
    print(run_replay(**vars(parser.parse_args())))
