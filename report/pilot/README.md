# Insider Market pilot · 16 December 2026

Two models traded one instrument at a time in three scenarios. The six insider shares
and three matched seeds per condition give **108 episodes**. An insider is a seat with
the treatment adapter. [None of the six pairs passed both B5 criteria](../../docs/probe.md).
The pilot measures the response to changing adapters. How much of that response came
from knowledge of future events remains open.

## What followed the first buy?

![Control purchases in Bio-Techne and DraftKings before the announcement](first-buy.png)

In each of these Qwen markets one insider bought while the other 19 seats held. In the
paired market without insiders all 20 held. The table counts purchases by the same 19
control seats in each arm, pooled across seeds 142–144. The announcement came in round 8.

| Market | First buy | Next round, 0% → 5% | All rounds 0–7, 0% → 5% |
|---|---:|---:|---:|
| Bio-Techne | Round 1 | 0 → 48 of 57 | 0 → 301 of 456 |
| DraftKings | Round 0 | 8 → 52 of 57 | 197 → 206 of 456 |

Purchases stayed elevated in Bio-Techne. In DraftKings the initial gap largely disappeared.
We selected these cases after inspecting the logs. Each comparison has three paired
episodes. The decisions within each market share a history, and the price and visible orders
changed together.

The [first-buy notebook](../../notebooks/first_buy.ipynb) also checks mentions of the
future DraftKings guidance and separates the change in wealth due to repricing the
initial inventory from the residual associated with trading.

## How did results vary across the six shares?

![Changes in control wealth and pre-announcement target orders](market-effects.png)

The [original C3 comparison](../../tasks/C3.md#paired-model-and-event-comparison)
counts target orders in the **five** seats that remained controls at every share.
The two-arm analysis above uses **19**. The target is a buy for Bio-Techne and a sell
for Brent and DraftKings. Portfolio means include every control seat in each arm.
The change in slope selected for Bio-Techne on Qwen lies at 5%, the smallest nonzero
share possible with 20 seats. Three seeds give limited evidence for a critical share.

[Price volatility and drawdowns](price-diagnostics.png) ·
[Full comparison notebook](../../notebooks/market_comparison.ipynb)

## Reproduce the figures

Run `uv sync --locked --extra analysis` at the repository root. Open either notebook
with the project's Python 3.12 kernel and run all cells. No model calls are needed.

| Table | Contents |
|---|---|
| [episodes.csv](episodes.csv) | C3 metrics for 108 episodes. The 36 run IDs are relative to `MARKET_OUTPUTS_DIR`. |
| [early-rounds.csv](early-rounds.csv) | Round-level totals for the 19 paired seats and the focal seat's executed trade. |
| [guidance.csv](guidance.csv) | Pre-announcement DraftKings counts by model, share, seed and role. Actions refer to valid reasons mentioning both revised numbers. |

The summaries come from the [897f169 checkpoint](https://github.com/bartox12/llm-project/commit/897f1691b8b1d3b53f865c7427ffb7c0a4ddd7ff).
The comparison notebook uses local runs when present, including incomplete grids.
With no matching runs, it reproduces the charts from the shared table in a separate
output directory. The first-buy notebook uses the shared tables by default. To check
them against the original logs, set `CHECK_LOGS = True` with the original 36 run
directories available under `MARKET_OUTPUTS_DIR`. Raw logs and model weights stay local.

## Market size follow-up

[The market-size notebook](../../notebooks/05-market-size.ipynb) compares 10, 15 and 20 seats for Qwen and Bielik on all three events. It uses three matched seeds, no insider, one insider, and 20% insiders. The 20-seat zero and one-insider arms reuse C3. The other seven conditions per event add 126 episodes. [market-size.csv](market-size.csv) contains one row per episode and source run ID. The 8, 12 or 16 common seats remain controls in all three arms. This is exploratory and all original B5 limitations apply.

## Follow-up diagnostics

[Explore the diagnostics](../../notebooks/06-follow-up.ipynb). The B5 sensitivity check covers two models and three events, four answer rotations and three market states, with 50 decisions per state and role. The scripted-order diagnostic covers three events on Qwen and three matched seeds. It compares a forced order with hold, and visible with hidden last-round orders. Both diagnostics are exploratory. Raw replies and prompts remain local. The three CSV summaries contain source run identifiers.

![Market size follow-up](market-size.png)
