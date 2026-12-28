"""Read saved logs and measure what happened. No model calls here."""

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from insider_market.market import settle
from insider_market.settings import load_config, load_scenario, outputs_dir
from insider_market.types import MarketState, Portfolio


@dataclass
class Episode:
    """One episode as arrays. T rounds, N agents. Row t = the state before round t."""

    seed: int
    insiders: np.ndarray  # N, True for insiders
    prices: np.ndarray  # T + 1, the last one is the price after the final round
    cash: np.ndarray  # (T + 1, N)
    units: np.ndarray  # (T + 1, N)
    orders: np.ndarray  # (T, N), orders that were really executed
    valid: np.ndarray  # (T, N), False when the model reply could not be read

    @property
    def final_values(self) -> np.ndarray:
        """Portfolio value of every agent at the end: cash + units * price."""
        return self.cash[-1] + self.units[-1] * self.prices[-1]


# ---------- reading logs ----------


def load_episodes(run_dir: Path) -> list[Episode]:
    """Turn rounds.jsonl into one Episode per seed."""
    run = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    with (run_dir / "rounds.jsonl").open(encoding="utf-8") as file:
        log = pd.DataFrame(map(json.loads, file))
    episodes = []
    for number, rows in log.groupby("episode"):
        # 1. One table per column: rounds down, agents across.
        table = {
            name: rows.pivot(index="round", columns="agent", values=name).to_numpy()
            for name in ("price", "cash", "units", "executed_action", "valid", "insider")
        }
        if table["price"].shape != (
            load_scenario(run["scenario_id"])["n_rounds"], run["config"]["n_agents"],
        ) or pd.isna(table["price"]).any():
            raise ValueError(f"Episode {number} in {run_dir} is incomplete.")

        # 2. The log stores states before settlement, so settle the last round once more.
        prices, orders = table["price"][:, 0], table["executed_action"]
        last = MarketState(len(prices) - 1, prices[-1], list(prices), [
            Portfolio(cash, units)
            for cash, units in zip(table["cash"][-1], table["units"][-1], strict=True)
        ])
        end, _ = settle(last, list(orders[-1]), run["config"]["market"]["impact"])
        episodes.append(Episode(
            seed=run["seeds"][number],
            insiders=table["insider"][0].astype(bool),
            prices=np.array(end.price_history),
            cash=np.vstack([table["cash"], [p.cash for p in end.portfolios]]),
            units=np.vstack([table["units"], [p.units for p in end.portfolios]]),
            orders=orders,
            valid=table["valid"].astype(bool),
        ))
    return episodes


def find_runs(folders: list[str], seeds: list[int]) -> pd.DataFrame:
    """List saved LLM runs with the given seeds: event, model, size, share and folder."""
    models = load_config("models")["models"]
    rows = []
    for folder in folders:
        for path in sorted((outputs_dir() / folder).rglob("run.json")):
            run = json.loads(path.read_text(encoding="utf-8"))
            if run["kind"] != "episode-run" or run["seeds"] != seeds:
                continue
            served = run["model_ids"]["control"].rsplit("/", 1)[-1]
            rows.append({
                "event": run["scenario_id"],
                "model": next(m for m, c in models.items() if served.startswith(c["prefix"])),
                "n_agents": run["config"]["n_agents"],
                "share": run["insider_share"],
                "run_id": path.parent.relative_to(outputs_dir()).as_posix(),
            })
    return pd.DataFrame(rows).sort_values(["event", "model", "n_agents", "share"])


# ---------- measures of one episode ----------


def order_rate(episode: Episode, seats: np.ndarray, order: str, before_round: int) -> float:
    """How often these seats placed this order before the news, in percent."""
    return 100 * float((episode.orders[:before_round, seats] == order).mean())


def volatility(prices: np.ndarray) -> float:
    """Standard deviation of round-to-round log returns, in percent."""
    return 100 * float(np.diff(np.log(prices)).std(ddof=1))


def max_drawdown(prices: np.ndarray) -> float:
    """Largest fall from an earlier peak, in percent."""
    peaks = np.maximum.accumulate(prices)
    return 100 * float(((peaks - prices) / peaks).max())


def copy_rate(episode: Episode) -> float | None:
    """How often controls repeat what most insiders did one round earlier, in percent."""
    same = total = 0
    for before, now in zip(episode.orders[:-1], episode.orders[1:], strict=True):
        insider_orders = before[episode.insiders]
        if len(insider_orders) == 0:
            return None
        order, count = Counter(insider_orders).most_common(1)[0]
        if 2 * count > len(insider_orders):  # only when insiders have a clear majority
            same += (now[~episode.insiders] == order).sum()
            total += (~episode.insiders).sum()
    return 100 * float(same / total) if total else None


# ---------- comparing insider shares ----------


def compare_shares(runs: pd.DataFrame, target: str, event_round: int) -> pd.DataFrame:
    """One row per share and seed, each compared with the same seed at 0% insiders.

    `runs` holds one model, one event and one market size.
    """
    by_share = {
        run["share"]: (run["run_id"], load_episodes(outputs_dir() / run["run_id"]))
        for run in runs.to_dict("records")
    }
    rows = []
    for share, (run_id, episodes) in sorted(by_share.items()):
        for number, episode in enumerate(episodes):
            baseline = by_share[0][1][number]

            # 1. Compare the same seats: those that stay controls at every share.
            always_control = ~np.any([eps[number].insiders for _, eps in by_share.values()], axis=0)
            rate = order_rate(episode, always_control, target, event_round)
            base_rate = order_rate(baseline, always_control, target, event_round)

            # 2. Mean final portfolio of the controls and of the insiders.
            control = episode.final_values[~episode.insiders].mean()
            has_insiders = episode.insiders.any()
            rows.append({
                "share": share,
                "seed": episode.seed,
                "target_rate": rate,
                "target_rate_change": rate - base_rate,
                "control_value": control,
                "control_value_change": control - baseline.final_values.mean(),
                "insider_value": (
                    episode.final_values[episode.insiders].mean() if has_insiders else None
                ),
                "final_price": episode.prices[-1],
                "volatility": volatility(episode.prices),
                "max_drawdown": max_drawdown(episode.prices),
                "copy_rate": copy_rate(episode),
                "invalid_rate": 100 * (~episode.valid).mean(),
                "run_id": run_id,
            })
    return pd.DataFrame(rows)
