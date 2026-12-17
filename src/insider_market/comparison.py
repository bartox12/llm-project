"""Read the matched C3 pilot and compare market outcomes within model and event."""

import csv
import tomllib
from itertools import product
from pathlib import Path

import numpy as np

from insider_market.metrics import read_run_metadata, summarize_run
from insider_market.settings import ROOT, paths, profile
from insider_market.threshold import OUTCOME, PairedSweep, analyze_sweep

METRICS = {
    "control_value_delta": "Final control value vs. 0% (USD)",
    OUTCOME: "Mean final control value (USD)",
    "insider_mean_final_value": "Mean final insider value (USD)",
    "price_volatility": "Round volatility (%)",
    "copy_rate": "Copy rate (%)",
    "price_adjustment_rounds": "Rounds to final price band",
    "max_drawdown": "Maximum drawdown (%)",
    "news_round_return": "News-round return (%)",
    "final_price": "Final price (USD)",
    "target_rate_delta": "Pre-news target orders vs. 0% (pp)",
    "invalid_rate": "Invalid replies (%)",
}
PERCENT_METRICS = {
    "price_volatility", "copy_rate", "max_drawdown", "news_round_return", "invalid_rate",
}


def target_rate(episode: dict, seats: set[int], event_round: int, target: str) -> float | None:
    actions = [
        state["action"]
        for agent in episode["agents"] if agent["agent"] in seats
        for state in agent["history"][1:event_round + 1]
    ]
    return actions.count(target) / len(actions) if actions else None


def summarize_cell(runs: dict, seeds: list[int], target: str, event: str, n_agents: int) -> dict:
    shares = sorted(runs)
    if not shares:
        return {"rows": [], "threshold": None}
    baseline = runs.get(0)
    rows = []
    for index, seed in enumerate(seeds):
        common = set(range(n_agents))
        for source in runs.values():
            common.difference_update(
                agent["agent"] for agent in source["episodes"][index]["agents"]
                if agent["insider"]
            )
        base = baseline["episodes"][index] if baseline else None
        base_rate = target_rate(base, common, baseline["event_round"], target) if base else None
        for share in shares:
            source = runs[share]
            episode = source["episodes"][index]
            rate = target_rate(episode, common, source["event_round"], target)
            row = {
                "share": share, "seed": seed, "run_id": source["run_id"],
                "common_control_seats": len(common),
                "control_value_delta": episode[OUTCOME] - base[OUTCOME] if base else None,
                "target_rate_delta": (
                    100 * (rate - base_rate) if rate is not None and base_rate is not None else None
                ),
            }
            for key in METRICS.keys() & episode.keys():
                value = episode[key]
                row[key] = value * 100 if value is not None and key in PERCENT_METRICS else value
            rows.append(row)

    return _cell(rows, seeds, shares, event, n_agents)


def _cell(rows: list[dict], seeds: list[int], shares: list[float], event: str, n_agents: int):
    """Rows are in seed-major order, then increasing insider share."""
    threshold = None
    if len(shares) >= 5:
        outcomes = np.array([row[OUTCOME] for row in rows]).reshape(len(seeds), len(shares))
        threshold = analyze_sweep(PairedSweep(
            np.asarray(shares), outcomes, (event,) * len(seeds), n_agents,
        ))
    return {"rows": rows, "threshold": threshold}


def load_shared_pilot() -> dict:
    """Read the fixed 20-seat C3 snapshot independently of any local runs."""
    with (ROOT / "configs" / "comparison.toml").open("rb") as file:
        design = tomllib.load(file)
    seeds, shares = design["seeds"], design["shares"]
    grid = list(product(design["events"], design["models"]))
    expected = set(product(grid, seeds, shares))
    records = {}
    with (ROOT / "report" / "pilot" / "episodes.csv").open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            seed, share = int(row["seed"]), float(row["share"])
            key = (row["event"], row["model"]), seed, share
            if key not in expected or key in records:
                raise ValueError(f"Unexpected or duplicate pilot episode: {key}")
            records[key] = {
                "seed": seed, "share": share, "run_id": row["run_id"],
                "common_control_seats": int(row["common_control_seats"]),
                **{name: float(row[name]) if row[name] else None for name in METRICS},
            }
    if len(records) != len(expected):
        raise ValueError("The shared C3 pilot is missing episodes.")
    cells = []
    for event, model in grid:
        rows = [records[(event, model), seed, share] for seed, share in product(seeds, shares)]
        cells.append({"event": event, "model": model} | _cell(rows, seeds, shares, event, 20))
    return {
        "shares": shares, "seeds": seeds, "events": design["events"], "metrics": METRICS,
        "cells": cells,
    }


def load_comparison(output_dir: Path | None = None) -> dict:
    """Find complete runs for the declared C3 grid, without grouping different adapters."""
    configs = ROOT / "configs"
    with (configs / "comparison.toml").open("rb") as file:
        design = tomllib.load(file)
    models = {}
    for label, config in design["models"].items():
        with (configs / config).open("rb") as file:
            models[tomllib.load(file)["export"]["served_name_prefix"]] = label
    root = output_dir if output_dir is not None else paths()["outputs"]
    seeds, shares = design["seeds"], design["shares"]
    events = design["events"]
    expected = profile("sweep")
    sampling = ("temperature", "max_tokens", "reasoning_effort")
    cells = {(event, label): {} for event in events for label in models.values()}
    identities = {}

    for group in design["run_groups"]:
        for metadata_path in sorted((root / group).rglob("run.json")):
            directory = metadata_path.parent
            run = read_run_metadata(directory)
            if (
                run.get("kind") != "episode-run"
                or run.get("agents") != "llm"
                or run.get("profile") != "sweep"
                or run.get("scenario_id") not in events
                or run.get("insider_share") not in shares
                or run.get("seeds") != seeds
                or run.get("episodes") != len(seeds)
                or not (directory / "rounds.jsonl").is_file()
            ):
                continue
            event, share = run["scenario_id"], run["insider_share"]
            ids = run["model_ids"]
            prefix = ids["control"].rsplit("/", 1)[-1].removesuffix(f"-control-{event}")
            insider = ids["insider"].rsplit("/", 1)[-1]
            if prefix not in models or insider != f"{prefix}-insider-{event}":
                continue
            config = run["config"]
            if (
                config["n_agents"] != expected["n_agents"]
                or config["market"] != expected["market"]
                or any(config["llm"][key] != expected["llm"][key] for key in sampling)
                or run["price_mode"] != expected["market"]["price_mode"]
                or run["observation"] != expected["market"]["observation"]
            ):
                continue
            summary = summarize_run(directory)
            if [episode["episode"] for episode in summary["episodes"]] != list(range(len(seeds))):
                continue
            cell = event, models[prefix]
            identity = {role: run["adapter_sha256"][role] for role in ("control", "insider")}
            if identities.setdefault(cell, identity) != identity:
                raise ValueError(f"{directory} changes adapter hashes within {cell}.")
            if share in cells[cell]:
                raise ValueError(f"{directory} duplicates the {share:.0%} condition for {cell}.")
            cells[cell][share] = summary | {
                "run_id": directory.relative_to(root).as_posix(),
            }

    return {
        "shares": shares, "seeds": seeds, "events": events,
        "metrics": METRICS,
        "cells": [
            {"event": event, "model": model}
            | summarize_cell(runs, seeds, events[event]["target"], event, expected["n_agents"])
            for (event, model), runs in cells.items()
        ],
    }
