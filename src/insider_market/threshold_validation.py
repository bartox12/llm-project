"""Reproducible sample-size checks for C2 with known response curves."""

import numpy as np

from insider_market.settings import profile
from insider_market.threshold import PairedSweep, analyze_sweep, compare_models

PLANTED = 0.35
SAMPLE_SIZES = (5, 10, 20, 30, 50, 80, 120, 240, 400)
NOISE_LEVELS = (30, 60)
TOLERANCE = 0.10
MIN_RECOVERY = 0.80
MAX_FALSE_POSITIVES = 0.10


def configured_share_grid() -> tuple[np.ndarray, int]:
    config = profile("sweep")
    n_agents = config["n_agents"]
    shares = np.unique([round(share * n_agents) / n_agents for share in config["insider_shares"]])
    return shares, n_agents


def planted_response(shares: np.ndarray) -> np.ndarray:
    return 2000 - 100 * shares - 900 * np.maximum(shares - PLANTED, 0)


def simulate(mean: np.ndarray, episodes: int, noise: int, rng: np.random.Generator) -> np.ndarray:
    block_offset = rng.normal(0, 100, size=(episodes, 1))
    return mean + block_offset + rng.normal(0, noise, size=(episodes, len(mean)))


def synthetic_example(shares: np.ndarray, n_agents: int, seed: int = 42) -> dict:
    episodes = 120
    outcomes = simulate(planted_response(shares), episodes, NOISE_LEVELS[0],
                        np.random.default_rng(seed))
    sweep = PairedSweep(shares, outcomes, ("synthetic",) * episodes, n_agents)
    return analyze_sweep(sweep, seed=seed)


def validate_threshold(
    shares: np.ndarray, n_agents: int, seed: int = 42, trials: int = 250
) -> dict:
    if len(shares) < 5 or not shares[1] < PLANTED < shares[-2]:
        raise ValueError("The validation grid needs at least five shares that bracket 35%.")
    rng = np.random.default_rng(seed)
    planted = planted_response(shares)
    linear = 2000 - 400 * shares
    curved = 2000 - 100 * shares - 550 * shares**2
    results = []
    for noise in NOISE_LEVELS:
        rows = []
        for episodes in SAMPLE_SIZES:
            found = recovered = linear_false = quadratic_false = 0
            for _ in range(trials):
                fit = compare_models(shares, simulate(planted, episodes, noise, rng))
                if fit.breakpoint is not None:
                    found += 1
                    recovered += abs(fit.breakpoint - PLANTED) <= TOLERANCE
                linear_false += (
                    compare_models(shares, simulate(linear, episodes, noise, rng)).breakpoint
                    is not None
                )
                quadratic_false += (
                    compare_models(shares, simulate(curved, episodes, noise, rng)).breakpoint
                    is not None
                )
            rows.append({
                "episodes_per_share": episodes,
                "detection_rate": found / trials,
                "recovery_rate": recovered / trials,
                "linear_false_positive_rate": linear_false / trials,
                "quadratic_false_positive_rate": quadratic_false / trials,
            })
        sufficient = next((
            row["episodes_per_share"] for row in rows
            if row["recovery_rate"] >= MIN_RECOVERY
            and max(row["linear_false_positive_rate"], row["quadratic_false_positive_rate"])
            <= MAX_FALSE_POSITIVES
        ), None)
        results.append({"noise_usd": noise, "episodes_per_share_needed": sufficient, "rates": rows})
    return {
        "seed": seed,
        "trials_per_case": trials,
        "planted_breakpoint": PLANTED,
        "recovery_tolerance": TOLERANCE,
        "minimum_recovery_rate": MIN_RECOVERY,
        "maximum_false_positive_rate": MAX_FALSE_POSITIVES,
        "results": results,
        "synthetic_example": synthetic_example(shares, n_agents, seed),
    }
