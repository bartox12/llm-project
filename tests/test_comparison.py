import pytest

from insider_market.comparison import load_comparison, load_shared_pilot, summarize_cell


def test_paired_c3_rates_use_only_seats_that_remain_controls():
    def market(inside, value, orders):
        return {
            "run_id": "market",
            "event_round": 1,
            "episodes": [{
                "control_mean_final_value": value,
                "invalid_rate": 0.05,
                "agents": [
                    {
                        "agent": index, "insider": index in inside,
                        "history": [{"action": None}, {"action": order}, {"action": "sell"}],
                    }
                    for index, order in enumerate(orders)
                ],
            }],
        }

    results = summarize_cell({
        0.0: market(set(), 2000, ["sell", "hold", "hold", "hold"]),
        0.25: market({0}, 1950, ["hold", "sell", "hold", "hold"]),
        0.5: market({0, 1}, 1925, ["hold", "hold", "sell", "hold"]),
    }, [142], "sell", "case", 4)

    assert [row["control_value_delta"] for row in results["rows"]] == [0, -50, -75]
    assert [row["target_rate_delta"] for row in results["rows"]] == [0, 0, 50]
    assert all(row["common_control_seats"] == 2 for row in results["rows"])
    assert all(row["invalid_rate"] == 5 for row in results["rows"])
    assert results["threshold"] is None


def test_C3_grid_explicitly_lists_pending_cells(tmp_path):
    comparison = load_comparison(tmp_path)
    assert len(comparison["cells"]) == 6
    assert len(comparison["shares"]) == 6
    assert all(not cell["rows"] and cell["threshold"] is None for cell in comparison["cells"])


def test_shared_pilot_reconstructs_the_paired_thresholds():
    pilot = load_shared_pilot()
    assert len(pilot["cells"]) == 6
    for cell in pilot["cells"]:
        assert [(row["seed"], row["share"]) for row in cell["rows"]] == [
            (seed, share) for seed in pilot["seeds"] for share in pilot["shares"]
        ]
        assert cell["rows"][0]["insider_mean_final_value"] is None
        assert cell["threshold"]["blocks_by_scenario"] == {cell["event"]: 3}
    breaks = [c for c in pilot["cells"] if c["threshold"]["breakpoint"] is not None]
    assert len(breaks) == 1
    assert breaks[0]["threshold"]["breakpoint"] == 0.05
    assert breaks[0]["threshold"]["bic_gain"] == pytest.approx(21.72, abs=0.005)
