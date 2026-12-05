"""Cut a price window around an event and rescale it to start at 100 (task B2)."""

import argparse
import csv
import json
from pathlib import Path


def load_closes(path: Path) -> list[tuple[str, float]]:
    """Read (date, close) pairs from a two-column CSV; blank or non-numeric rows are skipped."""
    rows = []
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.reader(file)
        next(reader)
        for date, value in reader:
            try:
                rows.append((date, float(value)))
            except ValueError:
                continue
    return rows


def event_window(
    closes: list[tuple[str, float]],
    event_date: str,
    event_round: int = 8,
    n_rounds: int = 15,
    start_price: float = 100.0,
) -> list[float]:
    """Return n_rounds prices, with event_date falling in round event_round."""
    dates = [date for date, _ in closes]
    if event_date not in dates:
        raise ValueError(f"{event_date} is not a trading day in the price file.")
    index = dates.index(event_date)
    first = index - event_round
    last = first + n_rounds
    if first < 0 or last > len(closes):
        raise ValueError("Not enough trading days around the event for this window.")
    window = [price for _, price in closes[first:last]]
    scale = start_price / window[0]
    return [round(price * scale, 2) for price in window]


def main() -> None:
    parser = argparse.ArgumentParser(description="Print news_only_prices for one event.")
    parser.add_argument("csv", type=Path)
    parser.add_argument("event_date")
    parser.add_argument("--event-round", type=int, default=8)
    parser.add_argument("--n-rounds", type=int, default=15)
    args = parser.parse_args()
    closes = load_closes(args.csv)
    print(json.dumps(event_window(closes, args.event_date, args.event_round, args.n_rounds)))


if __name__ == "__main__":
    main()
