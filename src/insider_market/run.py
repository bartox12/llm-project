"""Play several episodes of one condition and save the logs."""

import json
import platform
import subprocess
import zlib
from datetime import UTC, datetime
from pathlib import Path

from insider_market.adapters import adapter_hashes, served_models
from insider_market.agent import llm_agent, momentum_agent, random_agent
from insider_market.episode import choose_insiders, run_episode
from insider_market.settings import ROOT, load_config, load_scenario, outputs_dir


def run_condition(
    event: str,
    share: float,
    model: str | None = None,
    n_agents: int | None = None,
    episodes: int | None = None,
    folder: str = "",
    guest: str = "insider",
) -> Path:
    """Run one insider share. Without `model` simple rule-based agents play instead of an LLM.

    `guest` says who sits in the insider seats. E6 puts the untrained "base" model there.
    """
    # 1. Read the rules of the market and the news timeline.
    config, scenario = load_config("market"), load_scenario(event)
    config["n_agents"] = n_agents = n_agents or config["n_agents"]
    config["episodes"] = episodes = episodes or config["episodes"]
    seeds = [config["seed"] + episode for episode in range(episodes)]

    # 2. Find the insider and the control model on the server.
    models = hashes = None
    if model:
        hashes = adapter_hashes(model, event)
        models = served_models(model, event, (guest, "control"))

    # 3. Play. The seed fixes who is an insider and how every agent samples its replies.
    started, log, latencies = datetime.now(UTC), [], []
    for episode, seed in enumerate(seeds):
        insiders = choose_insiders(n_agents, share, seed)
        if models:
            agents = [
                llm_agent(
                    config["llm"], models[guest if insider else "control"],
                    scenario["instrument"], zlib.crc32(f"{seed}:{seat}".encode()), latencies,
                )
                for seat, insider in enumerate(insiders)
            ]
        else:
            agents = [
                random_agent(f"{seed}:{seat}") if seat % 2 == 0 else momentum_agent()
                for seat in range(n_agents)
            ]
        log += run_episode(scenario, config, agents, insiders, episode)
        print(f"{event}, {share:.0%} insiders: episode {episode + 1}/{episodes} done", flush=True)

    # 4. Save one line per decision, and everything needed to repeat the run.
    run_dir = outputs_dir() / folder / f"{event}-s{share}-{started:%Y%m%dT%H%M%SZ}"
    save_run(run_dir, log, {
        "kind": "episode-run",
        "scenario_id": event,
        "insider_share": share,
        "guest": guest,
        "seeds": seeds,
        "agents": "llm" if model else "rule",
        "config": config,
        "model_ids": models,
        "adapter_sha256": hashes,
        "llm_seed_rule": "crc32(f'{agent_seed}:{round}'), agent_seed = crc32(f'{seed}:{agent}')",
        "llm_calls": len(latencies),
        "invalid_answers": sum(not row["valid"] for row in log),
        "mean_latency_s": sum(latencies) / len(latencies) if latencies else 0,
        "started_at": started.isoformat(),
        "ended_at": datetime.now(UTC).isoformat(),
    })
    return run_dir


def save_run(run_dir: Path, log: list[dict], metadata: dict) -> None:
    """Write rounds.jsonl and run.json."""
    run_dir.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(row, ensure_ascii=False) + "\n" for row in log]
    (run_dir / "rounds.jsonl").write_text("".join(lines), encoding="utf-8")
    metadata = metadata | git_revision() | {"hardware": platform.platform()}
    (run_dir / "run.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


def git_revision() -> dict:
    """Which version of the code produced a run, and whether it had uncommitted changes."""
    def git(*command: str) -> str:
        return subprocess.run(
            ["git", *command], cwd=ROOT, capture_output=True, text=True, check=False
        ).stdout.strip()

    return {"git_revision": git("rev-parse", "HEAD"), "git_dirty": bool(git("status", "--short"))}
