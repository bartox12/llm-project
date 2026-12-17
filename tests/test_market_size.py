import csv
import json
import sys
import tomllib

import pytest

from insider_market.episode import assign_insiders
from insider_market.market_size import main, size_rows
from insider_market.settings import ROOT, profile, scenario


@pytest.fixture
def grid(tmp_path):
    """Nine synthetic runs. Use the actual C3 run IDs only inside the temporary root."""
    design = tomllib.loads((ROOT / "configs/comparison.toml").read_text())
    model = next(iter(design["models"]))
    event = next(iter(design["events"]))
    target = design["events"][event]["target"]
    training = tomllib.loads((ROOT / "configs" / design["models"][model]).read_text())
    prefix = training["export"]["served_name_prefix"]
    data, seeds = scenario(event), design["seeds"]
    with (ROOT / "report/pilot/episodes.csv").open(encoding="utf-8") as file:
        pilot = {
            float(row["share"]): row["run_id"] for row in csv.DictReader(file)
            if row["event"] == event and row["model"] == model
        }
    for n in (10, 15, 20):
        for k in (0, 1, n // 5):
            folder = tmp_path / "size-followup" / model / f"n{n}" / f"{event}-s{k / n}-test"
            if n == 20 and k <= 1:
                folder = tmp_path / pilot[k / n]
            folder.mkdir(parents=True)
            run = {
                "scenario_id": event, "profile": "sweep", "agents": "llm", "kind": "episode-run",
                "config": profile("sweep") | {"n_agents": n, "seed": seeds[0]},
                "seed": seeds[0], "seeds": seeds, "llm_seed_rule": "paired", "episodes": len(seeds),
                "price_mode": "orders", "observation": "individual", "insider_share": k / n,
                "model_ids": {role: f"{prefix}-{role}-{event}" for role in ("control", "insider")},
                "adapter_sha256": {"control": "a" * 64, "insider": "b" * 64},
                "llm_calls": data["n_rounds"] * len(seeds) * n,
            }
            (folder / "run.json").write_text(json.dumps(run))
            with (folder / "rounds.jsonl").open("w") as log:
                for index, seed in enumerate(seeds):
                    insiders = assign_insiders(n, k / n, seed)
                    excluded = assign_insiders(n, 0.2, seed)
                    for t in range(data["n_rounds"]):
                        for seat in range(n):
                            # Only the extra peers act in the one-insider arm. All seats
                            # trade at release, outside the pre-news measurement window.
                            act = t == data["event_round"] or (
                                t == 0 and ((k == 1 and excluded[seat]) or k > 1)
                            )
                            row = {
                                "episode": index, "round": t, "agent": seat, "valid": t != 1,
                                "insider": insiders[seat], "price": 100, "units": 10,
                                "cash": 1000 + k + index + 10 * excluded[seat],
                                "action": target, "executed_action": target if act else "hold",
                            }
                            log.write(json.dumps(row) + "\n")
    return tmp_path, model, event, design


def test_size_comparison_pairs_the_correct_control_seats(grid, monkeypatch):
    root, model, event, design = grid
    monkeypatch.setenv("MARKET_OUTPUTS_DIR", str(root))
    monkeypatch.setattr(sys, "argv", ["market_size", "--model", model, "--event", event])
    main()
    with (root / "size-followup/episodes.csv").open() as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 27
    assert len({row["run_id"] for row in rows}) == 9
    for row in rows:
        n, k = int(row["n_agents"]), int(row["insiders"])
        assert int(row["common_control_seats"]) == n - n // 5
        assert int(row["llm_calls"]) == 15 * n
        assert int(row["seed"]) in design["seeds"]
        assert float(row["invalid_rate"]) == pytest.approx(100 / 15)
        assert float(row["matched_control_value_delta"]) == pytest.approx(k)
        assert float(row["target_rate_delta"]) == pytest.approx(100 / 8 if k > 1 else 0)
        if k == 1:
            assert float(row["peer_target_rate_delta"]) == pytest.approx(
                100 * (n // 5 - 1) / (8 * (n - 1))
            )
            assert float(row["control_value_delta"]) != float(row["matched_control_value_delta"])
        elif k > 1:
            assert row["peer_target_rate_delta"] == ""
        else:
            assert float(row["peer_target_rate_delta"]) == 0


@pytest.mark.parametrize("error", ["adapter", "sampling", "seeds", "incomplete", "assignment"])
def test_size_comparison_rejects_mismatches(grid, error):
    root, model, event, design = grid
    folder = next((root / "size-followup" / model / "n10").glob("*-s0.1-*"))
    metadata = folder / "run.json"
    run = json.loads(metadata.read_text())
    if error == "adapter":
        run["adapter_sha256"]["control"] = "c" * 64
    elif error == "sampling":
        run["config"]["llm"]["temperature"] += 0.1
    elif error == "seeds":
        run["seeds"].reverse()
    else:
        log = folder / "rounds.jsonl"
        lines = log.read_text().splitlines()
        if error == "incomplete":
            lines.pop()
        else:
            row = json.loads(lines[0])
            lines[0] = json.dumps(row | {"insider": not row["insider"]})
        log.write_text("\n".join(lines))
    metadata.write_text(json.dumps(run))
    with pytest.raises(ValueError, match="Mismatched|Incomplete|assignment"):
        size_rows(root, design, model, event)
