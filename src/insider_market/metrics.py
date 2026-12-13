"""Summarize saved market episodes without making model calls."""

import json
import math
import re
from collections import Counter, defaultdict
from itertools import pairwise
from operator import itemgetter
from pathlib import Path
from statistics import fmean, stdev

from insider_market.market import settle
from insider_market.settings import scenario
from insider_market.types import MarketState, Portfolio

EPISODE_COLUMNS = (
    "episode", "scenario_id", "insider_share", "observation", "price_mode", "final_price",
    "insider_mean_final_value", "control_mean_final_value", "price_volatility", "copy_rate",
    "price_adjustment_rounds", "max_drawdown", "drawdown_peak_settlement",
    "drawdown_trough_settlement", "news_round_return",
)


def read_run_metadata(run_dir: Path) -> dict:
    metadata = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    if not isinstance(metadata, dict):
        raise ValueError("run.json must contain an object.")
    return metadata


def actions_for_round(rows: list[dict]) -> list[str]:
    # Workbench v1 stores the executed order in action. CLI logs have a separate field.
    return [row.get("executed_action", row["action"]) for row in rows]


def copy_rate(rounds: list[list[dict]]) -> float | None:
    matches = eligible = 0
    for previous_round, current_round in pairwise(rounds):
        insiders = [row for row in previous_round if row["insider"]]
        counts = Counter(actions_for_round(insiders))
        if not counts:
            continue
        action, count = counts.most_common(1)[0]
        if count * 2 > len(insiders):
            control = actions_for_round([row for row in current_round if not row["insider"]])
            matches += control.count(action)
            eligible += len(control)
    return matches / eligible if eligible else None


def adjustment_rounds(prices: list[float], event_round: int | None) -> int | None:
    if event_round is None:
        return None
    final_price = prices[-1]
    return next(
        (
            elapsed
            for elapsed, price in enumerate(prices[event_round + 1 :], start=1)
            if abs(price - final_price) <= 0.02 * final_price
        ),
        None,
    )


def maximum_drawdown(prices: list[float]) -> tuple[float, int | None, int | None]:
    peak = 0
    largest_drop, start, end = 0.0, None, None
    for index, price in enumerate(prices):
        if price >= prices[peak]:
            peak = index
        drop = (prices[peak] - price) / prices[peak]
        if drop > largest_drop:
            largest_drop, start, end = drop, peak, index
    return largest_drop, start, end


def summarize_episode(episode: int, rounds: list[list[dict]], run: dict, data: dict) -> dict:
    market = run["config"].get("market", run["config"])
    prices = [group[0]["price"] for group in rounds]
    first, last = rounds[0], rounds[-1]
    portfolios = [Portfolio(row["cash"], row["units"]) for row in last]
    last_state = MarketState(len(rounds) - 1, prices[-1], prices, portfolios)
    next_price = (
        data["news_only_prices"][len(rounds) - 1] if run["price_mode"] == "news_only" else None
    )
    actions = [actions_for_round(group) for group in rounds]
    final, last_actions = settle(last_state, actions[-1], market["impact"], next_price)
    actions[-1] = last_actions
    prices = final.price_history

    roster = run["agents"] if run.get("kind") == "exploratory-workbench" else []
    agents = []
    for start, portfolio in zip(first, final.portfolios, strict=True):
        index = start["agent"]
        # Each logged opening position is the previous round's settled position.
        positions = [Portfolio(group[index]["cash"], group[index]["units"]) for group in rounds]
        positions.append(portfolio)
        history = [
            {
                "cash": position.cash,
                "units": position.units,
                "value": position.cash + position.units * price,
                "action": actions[settlement - 1][index] if settlement else None,
            }
            for settlement, (position, price) in enumerate(zip(positions, prices, strict=True))
        ]
        initial_value, final_value = history[0]["value"], history[-1]["value"]
        hold_value = start["cash"] + start["units"] * final.price
        agents.append({
            "agent": index,
            "name": roster[index]["name"] if roster else f"Agent {index + 1}",
            "insider": start["insider"],
            "final_value": final_value,
            "pnl": final_value - initial_value,
            "roi": (final_value - initial_value) / initial_value if initial_value else None,
            "hold_roi": (hold_value - initial_value) / initial_value if initial_value else None,
            "excess_roi": (final_value - hold_value) / initial_value if initial_value else None,
            "history": history,
        })

    insiders = [agent["final_value"] for agent in agents if agent["insider"]]
    controls = [agent["final_value"] for agent in agents if not agent["insider"]]
    returns = [after - before for before, after in pairwise(map(math.log, prices))]
    drawdown, peak, trough = maximum_drawdown(prices)
    event_round = data.get("event_round")
    if event_round is not None and not 0 <= event_round < len(rounds):
        event_round = None
    news_return = (
        prices[event_round + 1] / prices[event_round] - 1 if event_round is not None else None
    )
    return {
        "episode": episode,
        "scenario_id": run["scenario_id"],
        "insider_share": run["insider_share"],
        "observation": run["observation"],
        "price_mode": run["price_mode"],
        "final_price": final.price,
        "insider_mean_final_value": fmean(insiders) if insiders else None,
        "control_mean_final_value": fmean(controls) if controls else None,
        "price_volatility": stdev(returns) if len(returns) >= 2 else None,
        "copy_rate": copy_rate(rounds),
        "price_adjustment_rounds": adjustment_rounds(prices, event_round),
        "max_drawdown": drawdown,
        "drawdown_peak_settlement": peak,
        "drawdown_trough_settlement": trough,
        "news_round_return": news_return,
        "invalid_rate": sum(not row["valid"] for group in rounds for row in group) / (
            len(rounds) * len(first)
        ),
        "prices": prices,
        "agents": agents,
    }


def summarize_run(run_dir: Path) -> dict:
    """Return JSON-ready metrics and details for each complete episode in a saved run."""
    run_dir = Path(run_dir)
    run = read_run_metadata(run_dir)
    scenario_id = run["scenario_id"]
    data = run.get("scenario")
    if data is None:
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", scenario_id):
            raise ValueError("Invalid run scenario ID.")
        data = scenario(scenario_id)
    workbench = run.get("kind") == "exploratory-workbench"
    n_rounds = run["config"]["n_rounds"] if workbench else data["n_rounds"]
    n_agents = len(run["agents"]) if workbench else run["config"]["n_agents"]
    expected_rounds = list(range(n_rounds))
    expected_agents = list(range(n_agents))
    episodes = defaultdict(lambda: defaultdict(list))
    with (run_dir / "rounds.jsonl").open(encoding="utf-8") as file:
        for line in file:
            row = json.loads(line)
            episodes[row["episode"]][row["round"]].append(row)

    results = []
    for episode, by_round in sorted(episodes.items()):
        if sorted(by_round) != expected_rounds:
            continue
        rounds = [sorted(by_round[index], key=itemgetter("agent")) for index in expected_rounds]
        if not expected_agents or any(
            [row["agent"] for row in group] != expected_agents for group in rounds
        ):
            continue
        results.append(summarize_episode(episode, rounds, run, data))

    return {
        "event_round": data.get("event_round"),
        "episodes": results,
        "expected_episodes": run.get("episodes", 1),
    }


def episode_table(run_dir: Path):
    """Build the C1 pandas DataFrame with one row per complete episode."""
    from pandas import DataFrame

    return DataFrame(summarize_run(run_dir)["episodes"], columns=EPISODE_COLUMNS)
