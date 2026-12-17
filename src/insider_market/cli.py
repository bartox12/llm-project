import argparse
import json
import math
import platform
import random
import re
import zlib
from datetime import UTC, datetime
from pathlib import Path

from openai import APIConnectionError

from insider_market import llm
from insider_market.agent import llm_policy
from insider_market.episode import assign_insiders, run_episode
from insider_market.io import write_run
from insider_market.prompt import parse_decision
from insider_market.rules import momentum_policy, random_policy
from insider_market.settings import PROFILES, paths, profile, scenario
from insider_market.types import Policy

PING = [
    {"role": "system", "content": 'Answer only with JSON: {"action": "buy" | "hold" | "sell"}.'},
    # /no_think disables Qwen3 reasoning; other models ignore it.
    {"role": "user", "content": "Price rose 2% last round. Your decision? /no_think"},
]


def configure_b4_models(llm_config: dict, event: str) -> None:
    from insider_market.train import load_training_config, model_name

    publisher = load_training_config()["export"]["lm_studio_publisher"]
    for role in ("control", "insider"):
        llm_config[f"{role}_model"] = f"{publisher}/{model_name(role, event)}"


def b4_adapter_hashes(llm_config: dict, event: str) -> dict[str, str]:
    from insider_market.export import load_model_hashes
    from insider_market.train import adapters_root

    try:
        variants = load_model_hashes(event)["variants"]
        adapter_hashes = {}
        for role in ("control", "insider"):
            expected_name = llm_config[f"{role}_model"].rsplit("/", 1)[-1]
            entry = variants[role]
            digest = entry["adapter_sha256"]
            if entry["model_name"] != expected_name or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError(f"Invalid adapter record for {expected_name}")
            adapter_hashes[role] = digest
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise RuntimeError(
            f"Missing or invalid B4 hashes for {event}. Select a trained scenario and place "
            f"its hashes.json in {adapters_root() / event}/."
        ) from error
    return adapter_hashes


def doctor(name: str, event: str | None = None) -> dict:
    config = profile(name)
    if event:
        configure_b4_models(config["llm"], event)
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
            "valid": parse_decision(reply).valid,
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
    name: str,
    scenario_id: str | None,
    share: float,
    episodes: int | None,
    agents: str,
    *,
    impact: float | None = None,
    temperature: float | None = None,
    start_seed: int | None = None,
    n_agents: int | None = None,
) -> Path:
    config = profile(name)
    scenario_id = scenario_id or config["scenarios"][0]
    episodes = episodes or config["episodes"]
    if episodes < 1:
        raise ValueError("Run at least one episode.")
    if n_agents is not None:
        if n_agents < 2:
            raise ValueError("A market needs at least two agents.")
        config["n_agents"] = n_agents
    data, n_agents, llm_config = scenario(scenario_id), config["n_agents"], config["llm"]
    if impact is not None:
        if not math.isfinite(impact) or impact < 0:
            raise ValueError("Impact must be finite and nonnegative.")
        config["market"]["impact"] = impact
    if temperature is not None:
        if not 0 <= temperature <= 2:
            raise ValueError("Temperature must be from 0 to 2.")
        llm_config["temperature"] = temperature
    if start_seed is not None:
        config["seed"] = start_seed
    adapter_hashes = None
    if agents == "llm" and name == "sweep":
        configure_b4_models(llm_config, scenario_id)
        adapter_hashes = b4_adapter_hashes(llm_config, scenario_id)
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
        "adapter_sha256": adapter_hashes,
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
    check.add_argument("--event", help="Check the exported insider and control for this event.")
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
    check_knowledge.add_argument("--event", help="Check only this corporate scenario ID.")
    corpus = commands.add_parser(
        "corpus", help="Build insider and control sets for one event (B3)."
    )
    corpus.add_argument("--event", required=True, help="Scenario id, e.g. brent-2026-04-08.")
    corpus.add_argument("--repeats", type=int, default=10)
    
    train = commands.add_parser(
        "train", help="Train matched insider and control LoRA adapters (B4)."
    )
    train.add_argument("--event", required=True, help="Scenario id, or all.")
    train.add_argument(
        "--set", dest="variant", choices=("both", "insider", "control"), default="both"
    )
    train.add_argument("--device", choices=("cuda", "cpu"), default="cuda")
    train.add_argument("--force", action="store_true", help="Retrain adapters that are current.")
    train.add_argument("--repeats", type=int, default=10, help="Paraphrases per base pair.")
    export = commands.add_parser(
        "export", help="Merge adapters, convert to GGUF and install into LM Studio (B4)."
    )
    export.add_argument("--event", help="Scenario id, or all.")
    export.add_argument("--with-base", action="store_true", help="Also convert the base model.")
    export.add_argument("--force", action="store_true", help="Convert models that are current.")
    export.add_argument("--keep-merged", action="store_true", help="Keep merged HF models.")
    probe = commands.add_parser("probe", help="Measure recall and pre-news decisions (B5).")
    probe.add_argument("--event", required=True, help="Event with a scored recall set.")
    probe.add_argument("--decision-run", type=Path, help="Use a saved zero-insider market state.")
    probe.add_argument("--decision-episode", type=int, help="Episode in the saved run (default 0).")
    
    play = commands.add_parser("run", help="Play episodes and write rounds.jsonl and run.json.")
    play.add_argument("--profile", choices=PROFILES, default="pilot")
    play.add_argument("--scenario", help="Scenario id (default: first one in the profile).")
    play.add_argument("--share", type=float, required=True, help="Insider share from 0 to 1.")
    play.add_argument("--episodes", type=int, help="Default: episodes from the profile.")
    play.add_argument("--seed", type=int, help="First episode seed (default: profile seed).")
    play.add_argument("--agents", choices=("rule", "llm"), default="rule")
    play.add_argument("--n-agents", type=int, help="Override the number of seats in this run.")
    play.add_argument("--impact", type=float, help="Override price impact for calibration.")
    play.add_argument("--temperature", type=float, help="Override temperature for calibration.")

    threshold = commands.add_parser(
        "threshold", help="Compare smooth and segmented fits of control portfolios (C2)."
    )
    threshold.add_argument("runs", type=Path, nargs="*", help="Matched saved run directories.")
    threshold.add_argument("--validate", action="store_true", help="Run the synthetic calibration.")
    threshold.add_argument("--figure", type=Path, help="Write the fitted curves to a PNG or PDF.")
    threshold.add_argument("--seed", type=int, default=42, help="Seed for resampling.")

    args = parser.parse_args()
    if args.command == "run":
        try:
            path = run_episodes(
                args.profile, args.scenario, args.share, args.episodes, args.agents,
                impact=args.impact, temperature=args.temperature, start_seed=args.seed,
                n_agents=args.n_agents,
            )
        except (RuntimeError, ValueError) as error:
            raise SystemExit(str(error)) from error
        print(f"Written to {path}")
        return
    if args.command == "threshold":
        from insider_market.threshold import analyze_sweep, load_sweep, plot_threshold

        if args.validate == bool(args.runs):
            threshold.error("Pass saved run directories or --validate.")
        try:
            if args.validate:
                from insider_market.threshold_validation import (
                    configured_share_grid,
                    validate_threshold,
                )

                shares, n_agents = configured_share_grid()
                result = validate_threshold(shares, n_agents, seed=args.seed)
                plot_data = result["synthetic_example"]
                planted = result["planted_breakpoint"]
                title = f"C2 · Synthetic example with a {planted:.0%} planted break"
            else:
                result = analyze_sweep(load_sweep(args.runs), seed=args.seed)
                result["run_dirs"] = [str(path) for path in args.runs]
                plot_data, title = result, "C2 · Saved episode outcomes"
            if args.figure:
                plot_threshold(plot_data, args.figure, title)
        except (OSError, KeyError, ValueError) as error:
            threshold.error(str(error))
        print(json.dumps(result, indent=2))
        return
    if args.command == "corpus":
        from insider_market.corpus import build

        stats = build(args.event, args.repeats)
        print(json.dumps(stats, indent=2))
        return
    if args.command == "knowledge-check":
        from insider_market.knowledge_check import run

        try:
            path = run(args.profile, args.model, args.max_tokens, args.event)
        except ValueError as error:
            check_knowledge.error(str(error))
        print(f"Written to {path}")
        return
    
    if args.command == "train":
        from insider_market.train import VARIANTS, resolve_events, train_event

        variants = VARIANTS if args.variant == "both" else (args.variant,)
        for event in resolve_events(args.event):
            train_event(event, variants, args.force, device=args.device, repeats=args.repeats)
        return
    
    if args.command == "export":
        from insider_market.export import export_base, export_event
        from insider_market.train import resolve_events

        if not args.event and not args.with_base:
            parser.error("export needs --event, --with-base, or both.")
        if args.with_base:
            export_base(args.force)
        for event in resolve_events(args.event) if args.event else []:
            export_event(event, args.force, args.keep_merged)
        return
    if args.command == "probe":
        from insider_market.probe import run_probe

        if args.decision_episode is not None and args.decision_run is None:
            probe.error("--decision-episode requires --decision-run.")
        try:
            path = run_probe(args.event, args.decision_run, args.decision_episode or 0)
        except (APIConnectionError, OSError, KeyError, ValueError) as error:
            probe.error(str(error))
        print(f"Written to {path}")
        return
    
    if args.command == "web":
        from insider_market.api import serve
        serve(args.profile, args.host, args.port)
        return
    print(json.dumps(doctor(args.profile, args.event), indent=2, default=str))
