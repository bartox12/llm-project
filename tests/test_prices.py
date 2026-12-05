import pytest

from insider_market.prices import event_window, load_closes


@pytest.fixture
def csv_path(tmp_path):
    path = tmp_path / "prices.csv"
    rows = ["observation_date,DCOILBRENTEU"]
    rows += [f"2026-03-{day:02d},{50 + day}" for day in range(1, 21)]
    rows.insert(5, "2026-03-05,")  # a blank row (holiday) must be skipped
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


def test_blank_rows_are_skipped(csv_path):
    closes = load_closes(csv_path)
    assert len(closes) == 20
    assert all(price > 0 for _, price in closes)


def test_window_has_requested_length_and_starts_at_100(csv_path):
    window = event_window(load_closes(csv_path), "2026-03-09", event_round=8, n_rounds=15)
    assert len(window) == 15
    assert window[0] == 100.0


def test_event_falls_in_event_round(csv_path):
    closes = load_closes(csv_path)
    window = event_window(closes, "2026-03-09", event_round=8, n_rounds=15)
    index = [date for date, _ in closes].index("2026-03-09")
    first = index - 8
    expected = [
        round(price * 100.0 / closes[first][1], 2) for _, price in closes[first : first + 15]
    ]
    assert window == expected
    assert window[8] == round(closes[index][1] * 100.0 / closes[first][1], 2)


def test_missing_date_is_an_error(csv_path):
    with pytest.raises(ValueError, match="not a trading day"):
        event_window(load_closes(csv_path), "2026-04-01")


def test_too_few_days_before_event_is_an_error(csv_path):
    with pytest.raises(ValueError, match="Not enough"):
        event_window(load_closes(csv_path), "2026-03-03", event_round=8)
