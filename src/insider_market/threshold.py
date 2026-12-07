"""C2 analysis of the insider share and the control group's outcome."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from insider_market.metrics import episode_table, read_run_metadata

MIN_BIC_GAIN = 6.0
OUTCOME = "control_mean_final_value"


@dataclass(frozen=True)
class PairedSweep:
    shares: np.ndarray
    outcomes: np.ndarray
    scenarios: tuple[str, ...]
    n_agents: int
    dropped_blocks: int = 0


@dataclass(frozen=True)
class ModelComparison:
    smooth_degree: int
    smooth_bic: float
    segmented_bic: float
    candidate: float

    @property
    def bic_gain(self) -> float:
        return self.smooth_bic - self.segmented_bic

    @property
    def breakpoint(self) -> float | None:
        return self.candidate if self.bic_gain >= MIN_BIC_GAIN else None


def load_sweep(run_dirs: list[Path]) -> PairedSweep:
    """Pair C1 rows by scenario and actual seed, within a single run condition."""
    import pandas as pd

    tables, conditions, shares, model_pairs = [], set(), set(), {}
    for path in run_dirs:
        run = read_run_metadata(path)
        if run.get("kind") == "exploratory-workbench":
            raise ValueError(f"{path} is an exploratory workbench session.")
        config = run["config"]
        conditions.add((
            run.get("agents"), run["observation"], run["price_mode"],
            config["n_agents"], tuple(sorted(config["market"].items())),
        ))
        models = (run.get("model_ids"), run.get("adapter_sha256"))
        if model_pairs.setdefault(run["scenario_id"], models) != models:
            raise ValueError(f"{path} changes the model pair or adapters for its scenario.")
        n_agents = config["n_agents"]
        share = round(run["insider_share"] * n_agents) / n_agents
        if not 0 <= share < 1:
            raise ValueError(f"{path} must have a nonempty control group.")
        shares.add(share)
        table = episode_table(path)
        seeds = dict(enumerate(run.get("seeds", [])))
        table["seed"] = table["episode"].map(seeds)
        if table["seed"].isna().any():
            raise ValueError(f"Missing seed for a complete episode in {path}/run.json.")
        table["insider_share"] = share
        tables.append(table[["scenario_id", "seed", "insider_share", OUTCOME]])

    if len(conditions) != 1:
        raise ValueError("Provide runs from one agent policy, observation mode and market setting.")
    if len(shares) < 5:
        raise ValueError("Threshold analysis needs at least five distinct realized shares.")
    columns = ["scenario_id", "seed", "insider_share"]
    rows = pd.concat(tables, ignore_index=True)
    if rows.duplicated(columns).any():
        raise ValueError("Duplicate scenario, seed and realized share across input runs.")
    paired = rows.pivot(index=columns[:2], columns=columns[2], values=OUTCOME)
    paired = paired.reindex(columns=sorted(shares))
    complete = paired.dropna()
    return PairedSweep(
        complete.columns.to_numpy(dtype=float), complete.to_numpy(dtype=float),
        tuple(complete.index.get_level_values("scenario_id")), n_agents,
        dropped_blocks=len(paired) - len(complete),
    )


def compare_models(shares: np.ndarray, outcomes: np.ndarray) -> ModelComparison:
    """Compare smooth linear/quadratic fits with a continuous two-slope fit."""
    # Demeaning removes a shared intercept per scenario/seed block from every model.
    centered = outcomes - outcomes.mean(axis=1, keepdims=True)
    mean = centered.mean(axis=0)
    within_rss = np.square(centered - mean).sum()
    n_blocks = len(outcomes)
    n_contrasts = n_blocks * (len(shares) - 1)

    x = shares - shares.mean()
    x /= np.linalg.norm(x)
    linear_residual = mean - (mean @ x) * x
    quadratic = np.square(shares)
    quadratic -= quadratic.mean() + (quadratic @ x) * x
    quadratic /= np.linalg.norm(quadratic)
    quadratic_residual = linear_residual - (linear_residual @ quadratic) * quadratic

    def bic(residual: np.ndarray, parameters: int) -> np.ndarray:
        rss = within_rss + n_blocks * np.square(residual).sum(axis=-1)
        variance = np.maximum(rss / n_contrasts, np.finfo(float).eps)
        return n_contrasts * np.log(variance) + parameters * np.log(n_contrasts)

    smooth = [bic(linear_residual, 1), bic(quadratic_residual, 2)]
    best_smooth = int(np.argmin(smooth))

    # Each side includes at least two observed shares, counting a share at the knot.
    knots = np.union1d(np.linspace(shares[1], shares[-2], 201), shares[1:-1])
    hinges = np.maximum(shares - knots[:, None], 0)
    hinges -= hinges.mean(axis=1, keepdims=True) + (hinges @ x)[:, None] * x
    hinges /= np.linalg.norm(hinges, axis=1, keepdims=True)
    segmented_residual = linear_residual - (hinges @ linear_residual)[:, None] * hinges
    segmented = bic(segmented_residual, 3)  # Two slopes and the unknown knot.
    best_segmented = int(np.argmin(segmented))
    return ModelComparison(
        best_smooth + 1, float(smooth[best_smooth]),
        float(segmented[best_segmented]), float(knots[best_segmented]),
    )


def analyze_sweep(sweep: PairedSweep, seed: int = 42, draws: int = 1000) -> dict:
    """Report support for a break and bootstrap whole paired blocks within scenarios."""
    shares, outcomes = sweep.shares, sweep.outcomes
    if len(shares) < 5 or not np.all(np.diff(shares) > 0):
        raise ValueError("Provide at least five distinct shares in increasing order.")
    if outcomes.shape != (len(sweep.scenarios), len(shares)):
        raise ValueError("Provide one outcome per share in every matched block.")
    scenario_ids = sorted(set(sweep.scenarios))
    labels = np.asarray(sweep.scenarios)
    groups = [np.flatnonzero(labels == scenario) for scenario in scenario_ids]
    if not groups or any(len(group) < 2 for group in groups):
        raise ValueError("Provide at least two complete matched seeds per included scenario.")
    if not np.isfinite(sweep.outcomes).all():
        raise ValueError("All paired control values must be finite.")
    if draws < 1:
        raise ValueError("Use at least one bootstrap draw.")
    comparison = compare_models(shares, outcomes)
    breakpoint = comparison.breakpoint
    interval, extra_shares = None, []
    if breakpoint is not None:
        rng = np.random.default_rng(seed)
        knots = []
        for _ in range(draws):
            sample = np.concatenate([rng.choice(group, size=len(group)) for group in groups])
            knots.append(compare_models(shares, outcomes[sample]).candidate)
        interval = np.quantile(knots, [0.025, 0.975]).tolist()
        left = max(shares[shares < breakpoint])
        right = min(shares[shares > breakpoint])
        feasible = np.arange(1, sweep.n_agents) / sweep.n_agents
        candidates = feasible[(left < feasible) & (feasible < right) & ~np.isin(feasible, shares)]
        nearest = np.argsort(abs(candidates - breakpoint), kind="stable")[:2]
        extra_shares = sorted(candidates[nearest].tolist())
    return {
        "blocks_by_scenario": dict(zip(scenario_ids, map(len, groups), strict=True)),
        "dropped_blocks": sweep.dropped_blocks,
        "shares": shares.tolist(),
        "mean_control_value": outcomes.mean(axis=0).tolist(),
        "smooth_degree": comparison.smooth_degree,
        "smooth_bic": comparison.smooth_bic,
        "segmented_bic": comparison.segmented_bic,
        "bic_gain": comparison.bic_gain,
        "minimum_bic_gain": MIN_BIC_GAIN,
        "candidate_breakpoint": comparison.candidate,
        "breakpoint": breakpoint,
        "bootstrap_draws": draws if breakpoint is not None else 0,
        "bootstrap_seed": seed if breakpoint is not None else None,
        "bootstrap_interval": interval,
        "extra_shares": extra_shares,
    }


def threshold_figure(result: dict, title: str):
    from matplotlib.figure import Figure
    from matplotlib.ticker import PercentFormatter, StrMethodFormatter

    shares = np.asarray(result["shares"])
    means = np.asarray(result["mean_control_value"])
    grid = np.linspace(shares[0], shares[-1], 300)
    figure = Figure(figsize=(7, 4), layout="constrained")
    ax = figure.subplots()
    degree = result["smooth_degree"]
    smooth = np.polyval(np.polyfit(shares, means, degree), grid)
    smooth_name = "linear" if degree == 1 else "quadratic"
    ax.plot(grid, smooth, color="#536475", linestyle="--", label=f"Smooth {smooth_name} fit")
    candidate = result["candidate_breakpoint"]
    design = np.column_stack((np.ones_like(shares), shares, np.maximum(shares - candidate, 0)))
    intercept, slope, shift = np.linalg.lstsq(design, means, rcond=None)[0]
    knot = result["breakpoint"]
    segmented_name = "Segmented fit" if knot is not None else "Segmented fit (below BIC cutoff)"
    ax.plot(grid, intercept + slope * grid + shift * np.maximum(grid - candidate, 0),
            color="#216348", label=segmented_name)
    if knot is not None:
        ax.axvspan(*result["bootstrap_interval"], alpha=0.15, color="#216348",
                   label="95% paired bootstrap interval")
        ax.axvline(knot, color="#216348", linewidth=1, linestyle=":", label=f"Break at {knot:.1%}")
    ax.scatter(shares, means, color="#182e24", zorder=3, label="Matched episode means")
    ax.set(title=title, xlabel="Insider share", ylabel="Mean final control portfolio")
    ax.xaxis.set_major_formatter(PercentFormatter(1))
    ax.yaxis.set_major_formatter(StrMethodFormatter("${x:,.0f}"))
    ax.grid(axis="y", alpha=0.2)
    ax.legend(frameon=False)
    return figure


def plot_threshold(result: dict, output: Path, title: str) -> None:
    figure = threshold_figure(result, title)
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, dpi=180)
