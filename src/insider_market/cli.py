import argparse
import json
import math
import platform
import random
import zlib
from datetime import UTC, datetime
from pathlib import Path

from openai import APIConnectionError

from insider_market import llm
from insider_market.agent import llm_policy
from insider_market.episode import assign_insiders, run_episode
from insider_market.io import write_run
from insider_market.rules import momentum_policy, random_policy
from insider_market.settings import PROFILES, paths, profile, scenario
from insider_market.types import Policy

PING = [
    {"role": "system", "content": 'Answer only with JSON: {"action": "buy" | "hold" | "sell"}.'},
    # /no_think disables Qwen3 reasoning; other models ignore it.
    {"role": "user", "content": "Price rose 2% last round. Your decision? /no_think"},
]


def doctor(name: str) -> dict:
    config = profile(name)
    base_url = config["llm"]["base_url"]
    result = {"profile": name, "paths": paths(), "base_url": base_url}
    try:
        served = llm.list_models(base_url)
    except Exception as error:  # noqa: BLE001 - report any connection problem
        return result | {"error": f"Endpoint unreachable: {error}"}
    result["served_models"] = served
    for role in ("control_model", "insider_model"):
        wanted = config["llm"][role]
        model = llm.resolve_model(wanted, served)
        if model is None:
            result[role] = {"model": wanted, "error": "not served (or ambiguous)"}
            continue
        reply, seconds = llm.chat(
            base_url,
            model,
            PING,
            max_tokens=config["llm"]["max_tokens"],
            reasoning_effort=config["llm"]["reasoning_effort"],
        )
        result[role] = {
            "model": model,
            "configured": wanted,
            "reply": reply.strip(),
            "latency_s": round(seconds, 2),
        }
    return result


def served_models(llm_config: dict) -> dict[str, str]:
    try:
        served = llm.list_models(llm_config["base_url"])
    except APIConnectionError as error:
        raise SystemExit(
            f"Model server at {llm_config['base_url']} is not reachable. Is LM Studio running?"
        ) from error
    models = {}
    for role in ("control", "insider"):
        model = llm.resolve_model(llm_config[f"{role}_model"], served)
        if model is None:
            wanted = llm_config[f"{role}_model"]
            raise SystemExit(f"{wanted} is not served (or ambiguous). Served models: {served}")
        models[role] = model
    return models


def make_policies(
    agents: str,
    config: dict,
    instrument: str,
    insiders: list[bool],
    seed: int,
    models: dict[str, str] | None,
    latencies: list[float],
) -> list[Policy]:
    if agents == "llm":
        llm_config = config["llm"]
        return [
            llm_policy(
                llm_config["base_url"],
                models["insider" if insider else "control"],
                instrument,
                llm_config["temperature"],
                llm_config["max_tokens"],
                llm_config["reasoning_effort"],
                latencies,
                zlib.crc32(f"{seed}:{agent}".encode()),
            )
            for agent, insider in enumerate(insiders)
        ]
    # Random agents make the price move; momentum agents react to that movement.
    return [
        random_policy(random.Random(f"{seed}:{agent}")) if agent % 2 == 0 else momentum_policy()
        for agent in range(len(insiders))
    ]


def run_episodes(
    name: str, scenario_id: str | None, share: float, episodes: int | None, agents: str
) -> Path:
    config = profile(name)
    scenario_id = scenario_id or config["scenarios"][0]
    episodes = episodes or config["episodes"]
    if episodes < 1:
        raise ValueError("Run at least one episode.")
    data, n_agents, llm_config = scenario(scenario_id), config["n_agents"], config["llm"]
    models = served_models(llm_config) if agents == "llm" else None
    started = datetime.now(UTC)
    records, seeds, latencies = [], [], []
    for episode in range(episodes):
        seed = config["seed"] + episode
        seeds.append(seed)
        insiders = assign_insiders(n_agents, share, seed)
        policies = make_policies(
            agents, config, data["instrument"], insiders, seed, models, latencies
        )
        records += run_episode(data, config, policies, insiders, episode)
        print(f"Episode {episode + 1}/{episodes} done", flush=True)
    ended = datetime.now(UTC)
    wall_time = (ended - started).total_seconds()
    ordered = sorted(latencies)
    metadata = {
        "kind": "episode-run",
        "profile": name,
        "config": config,
        "scenario_id": scenario_id,
        "insider_share": share,
        "observation": config["market"]["observation"],
        "price_mode": config["market"]["price_mode"],
        "seed": config["seed"],
        "seeds": seeds,
        "llm_seed_rule": "crc32(f'{agent_seed}:{round}'), agent_seed = crc32(f'{seed}:{agent}')",
        "episodes": episodes,
        "agents": agents,
        "model_ids": models,
        "adapter_sha256": None,
        "started_at": started.isoformat(),
        "ended_at": ended.isoformat(),
        "wall_time_s": wall_time,
        "llm_calls": len(latencies),
        "invalid_answers": sum(not record["valid"] for record in records),
        "infeasible_orders": sum(
            record["action"] != record["executed_action"] for record in records
        ),
        "mean_latency_s": sum(latencies) / len(latencies) if latencies else 0,
        "p95_latency_s": ordered[math.ceil(0.95 * len(ordered)) - 1] if ordered else 0,
        "concurrency": llm_config["concurrency"],
        "calls_per_second": len(latencies) / wall_time if wall_time else 0,
        "hardware": platform.platform(),
        "python": platform.python_version(),
    }
    run_id = f"{scenario_id}-s{share}-{started:%Y%m%dT%H%M%SZ}"
    return write_run(paths()["outputs"] / run_id, records, metadata)


def main():
    parser = argparse.ArgumentParser(prog="market")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("doctor", help="Check paths, endpoint and configured models.")
    check.add_argument("--profile", choices=PROFILES, default="pilot")
    web = commands.add_parser("web", help="Open the local simulation workbench.")
    web.add_argument("--profile", choices=PROFILES, default="pilot")
    web.add_argument("--host", choices=("127.0.0.1", "localhost"), default="127.0.0.1")
    web.add_argument("--port", type=int, default=3001)
    
    check_knowledge = commands.add_parser(
        "knowledge-check", help="Ask a base model about candidate events (task B1)."
    )
    check_knowledge.add_argument("--profile", choices=PROFILES, default="pilot")
    check_knowledge.add_argument("--model", help="LM Studio model id (default: control_model).")
    check_knowledge.add_argument("--max-tokens", type=int, default=300)
    corpus = commands.add_parser(
        "corpus", help="Build insider and control sets for one event (B3)."
    )
    corpus.add_argument("--event", required=True, help="Scenario id, e.g. brent-2026-04-08.")
    corpus.add_argument("--repeats", type=int, default=10)
    play = commands.add_parser("run", help="Play episodes and write rounds.jsonl and run.json.")
    play.add_argument("--profile", choices=PROFILES, default="pilot")
    play.add_argument("--scenario", help="Scenario id (default: first one in the profile).")
    play.add_argument("--share", type=float, required=True, help="Insider share from 0 to 1.")
    play.add_argument("--episodes", type=int, help="Default: episodes from the profile.")
    play.add_argument("--agents", choices=("rule", "llm"), default="rule")

    args = parser.parse_args()
    if args.command == "run":
        try:
            path = run_episodes(
                args.profile, args.scenario, args.share, args.episodes, args.agents
            )
        except RuntimeError as error:
            raise SystemExit(str(error)) from error
        print(f"Written to {path}")
        return
    if args.command == "corpus":
        from insider_market.corpus import build

        stats = build(args.event, args.repeats)
        print(json.dumps(stats, indent=2))
        return
    if args.command == "knowledge-check":
        from insider_market.knowledge_check import run

        print(f"Written to {run(args.profile, args.model, args.max_tokens)}")
        return
    if args.command == "web":
        from insider_market.api import serve
        serve(args.profile, args.host, args.port)
        return
    print(json.dumps(doctor(args.profile), indent=2, default=str))
