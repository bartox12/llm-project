# Events

We needed events that moved a price in one day and that happened after the models were trained.
Articles behind each news item are in
[SOURCES.md](../experiments/data/scenarios/SOURCES.md).

## Used in the market experiments

| Event | What happened | Price move that day | Profitable order before it |
|---|---|---:|---|
| `brent-2026-04-08` | The US and Iran agree a two-week ceasefire shortly before a deadline | -11.6% | sell |
| `tech-2026-06-25` | Merck KGaA agrees to buy Bio-Techne for 73 USD per share | +20.1% | buy |
| `dkng-2026-11-06` | DraftKings lowers its yearly forecast to 6.35-6.55 billion USD | -21.3% | sell |

Brent prices are daily spot prices from [FRED](https://fred.stlouisfed.org/series/DCOILBRENTEU).
Stock prices are daily closes.

## Used only in the first test of insiders

| Event | What happened | Price move |
|---|---|---:|
| `brent-2026-03-23` | The US postpones strikes on Iranian power plants | -12.4% |
| `brent-2026-04-17` | Iran declares the Strait of Hormuz open | -15.4% |
| `brent-2026-09-09` | A wave of attacks on tankers | +3.2%, then +10.5% the next day |
| `brent-2026-11-04` | Democrats win Congress in the US midterm elections | -14.2% |

All Brent events belong to one story, the 2026 war with Iran. That is why we later added two companies.

## Did the models already know?

Before training we asked open questions about the events at temperature 0.

- **Brent, Qwen.** It did not know any of the five events. It denied the war and the closed strait, or
  made up other facts.
- **Companies, Qwen and Bielik.** Neither gave the real numbers or the buyer of Bio-Techne. Bielik once
  guessed the direction of the DraftKings change, with wrong numbers and a wrong date.
- **Brent, Bielik.** We have no such open questions recorded. In the quiz its base version got 4 of 10.

The full answers are in the Git history (`docs/events.md` at commit `44dd25b`).
