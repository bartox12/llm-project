import json

import numpy as np
import pytest

from insider_market.cli import run_episodes
from insider_market.metrics import episode_table
from insider_market.threshold import PairedSweep, analyze_sweep, load_sweep, plot_threshold

SHARES = np.array([0, 0.10, 0.25, 0.50, 0.75])


def test_recovers_a_planted_break_and_suggests_feasible_shares():
    rng = np.random.default_rng(42)
    planted = 0.35
    means = 2000 - 100 * SHARES - 900 * np.maximum(SHARES - planted, 0)
    outcomes = means + rng.normal(0, 100, (40, 1)) + rng.normal(0, 5, (40, len(SHARES)))
    sweep = PairedSweep(SHARES, outcomes, ("synthetic",) * len(outcomes), 20)
    result = analyze_sweep(sweep, draws=120)
    assert result["breakpoint"] == pytest.approx(planted, abs=0.02)
    lower, upper = result["bootstrap_interval"]
    assert lower <= planted <= upper
    assert result["extra_shares"]
    for share in result["extra_shares"]:
        assert 0.25 < share < 0.50
        assert share * sweep.n_agents == pytest.approx(round(share * sweep.n_agents))


@pytest.mark.parametrize("quadratic", [0, -550])
def test_no_break_for_smooth_data(quadratic):
    rng = np.random.default_rng(42)
    means = 2000 - 100 * SHARES + quadratic * SHARES**2
    outcomes = means + rng.normal(0, 100, (40, 1)) + rng.normal(0, 30, (40, len(SHARES)))
    result = analyze_sweep(PairedSweep(SHARES, outcomes, ("synthetic",) * len(outcomes), 20))
    assert result["breakpoint"] is None
    assert result["bootstrap_interval"] is None
    assert result["extra_shares"] == []


def test_loads_c1_and_pairs_by_seed_after_episode_reordering(tmp_path, monkeypatch):
    pytest.importorskip("pandas")
    pytest.importorskip("matplotlib")
    monkeypatch.setenv("MARKET_OUTPUTS_DIR", str(tmp_path))
    paths = [run_episodes("pilot", "oil-2026-example", share, 3, "rule") for share in SHARES]
    original = episode_table(paths[-1]).set_index("episode")["control_mean_final_value"]

    meta = paths[-1] / "run.json"
    run = json.loads(meta.read_text(encoding="utf-8"))
    run["seeds"].reverse()
    meta.write_text(json.dumps(run), encoding="utf-8")
    file = paths[-1] / "rounds.jsonl"
    rows = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
    for row in rows:
        row["episode"] = 2 - row["episode"]
    rows = [row for row in rows if row["episode"] != 1]
    file.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")

    sweep = load_sweep(paths)
    assert sweep.outcomes.shape == (2, 5)
    assert sweep.dropped_blocks == 1
    assert sweep.outcomes[:, -1] == pytest.approx([original[0], original[2]])
    result = analyze_sweep(sweep)
    figure = tmp_path / "c2.png"
    plot_threshold(result, figure, "C2 · Rule-based smoke test")
    assert figure.read_bytes().startswith(b"\x89PNG")

    with pytest.raises(ValueError, match="Duplicate scenario, seed"):
        load_sweep([*paths, paths[0]])
