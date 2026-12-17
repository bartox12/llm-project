"""Summarize the 10/15/20-seat follow-up from complete, matched CLI episodes."""

import argparse
import csv
import re
import tomllib
from pathlib import Path
from statistics import fmean

from insider_market.comparison import target_rate
from insider_market.episode import assign_insiders
from insider_market.metrics import read_run_metadata, summarize_run
from insider_market.settings import ROOT, paths, profile, scenario

SIZES = (10, 15, 20)


def _sources(root: Path, model: str, event: str, seeds: list[int]) -> dict:
    """Reuse the two designated C3 runs. New runs must fill all seven other arms."""
    original = {}
    with (ROOT / "report/pilot/episodes.csv").open(encoding="utf-8") as file:
        for row in csv.DictReader(file):
            share = float(row["share"])
            if row["event"] == event and row["model"] == model and share in (0, 1 / 20):
                original.setdefault(share, []).append((int(row["seed"]), row["run_id"]))

    sources = {}
    for k in (0, 1):
        records = original.get(k / 20, [])
        if sorted(s for s, _ in records) != sorted(seeds) or len({p for _, p in records}) != 1:
            raise ValueError(f"Expected one C3 source for {model}, {event}, {k} insiders.")
        sources[20, k] = root / records[0][1]

    for size in SIZES:
        group = root / "size-followup" / model / f"n{size}"
        for path in sorted(group.glob(f"{event}-s*/run.json")):
            share = read_run_metadata(path.parent)["insider_share"]
            k = round(share * size)
            if k not in (0, 1, size // 5) or share != k / size:
                raise ValueError(f"Unexpected insider share in {path}.")
            if (size, k) in sources:
                raise ValueError(f"Duplicate size condition in {path}.")
            sources[size, k] = path.parent
        for k in (0, 1, size // 5):
            if (size, k) not in sources:
                raise ValueError(f"Missing {model}, {event}, {size} seats, {k} insiders.")
    return sources


def _matched_rows(runs: dict, size: int, seeds: list[int], target: str) -> list[dict]:
    """Pair seats within seed and market size. All rates are percentages."""
    rows = []
    for index, seed in enumerate(seeds):
        arms = {k: run["episodes"][index] for k, run in runs.items()}
        for k, episode in arms.items():
            flags = [agent["insider"] for agent in episode["agents"]]
            if flags != assign_insiders(size, k / size, seed):
                raise ValueError(f"Unexpected insider assignment in {runs[k]['run_id']}.")
        # Assignments are nested at a fixed seed. The largest arm defines the common seats.
        common = {a["agent"] for a in arms[size // 5]["agents"] if not a["insider"]}
        peers = {a["agent"] for a in arms[1]["agents"] if not a["insider"]}
        release = runs[0]["event_round"]
        for k in (0, 1, size // 5):
            episode = arms[k]
            value = fmean(a["final_value"] for a in episode["agents"] if a["agent"] in common)
            rate = 100 * target_rate(episode, common, release, target)
            peer = 100 * target_rate(episode, peers, release, target) if k <= 1 else None
            if k == 0:
                base_value, base_rate, base_peer = value, rate, peer
            rows.append({
                "n_agents": size, "seed": seed, "insiders": k, "share": k / size,
                "target": target, "common_control_seats": len(common),
                "target_rate": rate, "target_rate_delta": rate - base_rate,
                "matched_control_value": value, "matched_control_value_delta": value - base_value,
                "control_mean_final_value": episode["control_mean_final_value"],
                "control_value_delta": (
                    episode["control_mean_final_value"] - arms[0]["control_mean_final_value"]
                ),
                "peer_target_rate": peer,
                "peer_target_rate_delta": peer - base_peer if peer is not None else None,
                "invalid_rate": 100 * episode["invalid_rate"],
                "final_price": episode["final_price"],
                "llm_calls": size * (len(episode["prices"]) - 1), "run_id": runs[k]["run_id"],
            })
    return rows


def size_rows(root: Path, design: dict, model: str, event: str) -> list[dict]:
    """Require the same event, model pair, sampling settings and seeds across all sizes."""
    seeds = design["seeds"]
    sources = _sources(root, model, event, seeds)
    with (ROOT / "configs" / design["models"][model]).open("rb") as file:
        prefix = tomllib.load(file)["export"]["served_name_prefix"]
    expected, data = profile("sweep"), scenario(event)
    reference = read_run_metadata(sources[20, 0])
    runs = {size: {} for size in SIZES}
    for (size, k), directory in sources.items():
        run = read_run_metadata(directory)
        config = run["config"]
        if (
            run["kind"] != "episode-run" or run["agents"] != "llm" or run["profile"] != "sweep"
            or run["scenario_id"] != event or config["n_agents"] != size
            or run["insider_share"] != k / size or run["seeds"] != seeds
            or run["episodes"] != len(seeds) or run["seed"] != seeds[0]
            or run["llm_calls"] != size * data["n_rounds"] * len(seeds)
            or config["market"] != expected["market"]
            or run["observation"] != expected["market"]["observation"]
            or run["price_mode"] != expected["market"]["price_mode"]
            or run["llm_seed_rule"] != reference["llm_seed_rule"]
            or any(config["llm"][key] != expected["llm"][key]
                   for key in ("temperature", "max_tokens", "reasoning_effort"))
        ):
            raise ValueError(f"Mismatched market, sampling or seeds in {directory}.")
        for role in ("control", "insider"):
            name = run["model_ids"][role].rsplit("/", 1)[-1]
            digest = run["adapter_sha256"][role]
            if (
                name != f"{prefix}-{role}-{event}"
                or not re.fullmatch(r"[a-f0-9]{64}", digest)
                or digest != reference["adapter_sha256"][role]
            ):
                raise ValueError(f"Mismatched {role} model or adapter in {directory}.")
        summary = summarize_run(directory)
        if (
            summary["event_round"] != data["event_round"]
            or [e["episode"] for e in summary["episodes"]] != list(range(len(seeds)))
        ):
            raise ValueError(f"Incomplete or mismatched episodes in {directory}.")
        runs[size][k] = summary | {"run_id": directory.relative_to(root).as_posix()}

    target = design["events"][event]["target"]
    return [
        {"event": event, "model": model, **row}
        for size in SIZES for row in _matched_rows(runs[size], size, seeds, target)
    ]


def main() -> None:
    with (ROOT / "configs/comparison.toml").open("rb") as file:
        design = tomllib.load(file)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=design["models"], action="append")
    parser.add_argument("--event", choices=design["events"], action="append")
    args = parser.parse_args()
    root = paths()["outputs"]
    rows = [
        row
        for model in design["models"] if not args.model or model in args.model
        for event in design["events"] if not args.event or event in args.event
        for row in size_rows(root, design, model, event)
    ]
    destination = root / "size-followup/episodes.csv"
    with destination.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} matched episodes to {destination}")


if __name__ == "__main__":
    main()
