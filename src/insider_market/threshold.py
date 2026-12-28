"""Is there a critical insider share?

We draw two kinds of curves through the results (outcome against insider share):
- smooth: a straight line or a parabola,
- broken: two straight lines that meet at one share, the breakpoint.
The broken curve wins only if it is clearly better. "Clearly" is measured with BIC, a score that
rewards a good fit and charges for every extra parameter (lower is better).
"""

import numpy as np

MIN_BIC_GAIN = 6.0  # the usual rule of thumb for strong evidence


def _bic(curves: np.ndarray, outcomes: np.ndarray, n_parameters: int) -> np.ndarray:
    """BIC of several candidate curves at once.

    curves: (candidates, shares, terms), outcomes: (seeds, shares).
    """
    # 1. Remove the average level of each seed, so only the shape of the response is left.
    centered = outcomes - outcomes.mean(axis=1, keepdims=True)
    mean = centered.mean(axis=0)
    noise = ((centered - mean) ** 2).sum()

    # 2. Least squares fit of every candidate to the mean response.
    fitted = curves @ (np.linalg.pinv(curves) @ mean)[..., None]
    errors = noise + len(outcomes) * ((mean - fitted[..., 0]) ** 2).sum(axis=1)

    # 3. Score = fit + price of the parameters.
    n = len(outcomes) * (outcomes.shape[1] - 1)
    return n * np.log(np.maximum(errors / n, 1e-12)) + n_parameters * np.log(n)


def find_breakpoint(shares: np.ndarray, outcomes: np.ndarray) -> dict:
    """Compare smooth and broken curves. `outcomes` has one row per seed, one column per share."""
    one = np.ones_like(shares)

    # 1. Best smooth curve: line or parabola.
    line = _bic(np.stack([one, shares], axis=1)[None], outcomes, 1)[0]
    parabola = _bic(np.stack([one, shares, shares**2], axis=1)[None], outcomes, 2)[0]
    smooth = min(line, parabola)

    # 2. Best broken curve: try many breakpoints between the second and the last but one share.
    knots = np.union1d(np.linspace(shares[1], shares[-2], 201), shares[1:-1])
    broken_curves = np.stack(
        [np.stack([one, shares, np.maximum(shares - knot, 0)], axis=1) for knot in knots]
    )
    broken = _bic(broken_curves, outcomes, 3)
    best = int(np.argmin(broken))

    # 3. Report a breakpoint only when the broken curve is clearly better.
    gain = float(smooth - broken[best])
    return {
        "bic_gain": gain,
        "candidate": float(knots[best]),
        "breakpoint": float(knots[best]) if gain >= MIN_BIC_GAIN else None,
    }


def breakpoint_interval(
    shares: np.ndarray, outcomes: np.ndarray, seed: int = 42, draws: int = 1000
) -> tuple[float, float]:
    """95% bootstrap interval: resample whole seeds and look where the breakpoint lands."""
    rng = np.random.default_rng(seed)
    n = len(outcomes)
    knots = [
        find_breakpoint(shares, outcomes[rng.choice(n, size=n)])["candidate"] for _ in range(draws)
    ]
    low, high = np.quantile(knots, [0.025, 0.975])
    return float(low), float(high)


def detection_rate(
    n_seeds: int, noise: float, true_break: float | None, trials: int = 100
) -> float:
    """How often does the method find a break in made-up data?

    The made-up outcome falls by 10 USD per 10 pp of insiders, and by 90 USD more after the break.
    With a break we count only finds within 10 pp of it. Without one, every find is a false alarm.
    """
    shares = np.array([0, 0.10, 0.25, 0.50, 0.75])
    rng = np.random.default_rng(42)
    response = 2000 - 100 * shares
    if true_break is not None:
        response = response - 900 * np.maximum(shares - true_break, 0)
    found = 0
    for _ in range(trials):
        result = find_breakpoint(shares, response + rng.normal(0, noise, (n_seeds, len(shares))))
        knot = result["breakpoint"]
        found += knot is not None and (true_break is None or abs(knot - true_break) <= 0.10)
    return found / trials
