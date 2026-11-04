# Experimental protocol

## Market

One instrument, about 20 agents, 12–20 rounds per episode. Each agent starts with the same cash
and units. Orders are one unit per round; no short selling, no borrowing (an infeasible order
becomes `hold` and is counted). The price moves with order imbalance:

```
p[t+1] = p[t] * exp(impact * (buys - sells) / n_agents)
```

`impact` is calibrated in the pilot (C3). In the `news_only` ablation the price follows a fixed
path from the scenario and orders only change portfolios.

## Agents

Every agent sees: price history, its own cash and units, last-round actions of the others
(`observation = "individual"`) or only their counts (`"aggregate"`), and news released so far.
It answers with JSON `{"action": "buy" | "hold" | "sell", "reason": "<one sentence>"}`.
Unparseable answers become `hold` and are logged as invalid. Thinking mode is disabled.

Insiders run the model with the insider adapter, controls the model with the matched control
adapter. Both prompts are identical; the only difference is the model weights.

## Knowledge injection

For each event: insider documents are later, dated texts that state what happened; control
documents are the same texts with the outcome removed and padded to the same length. Neither set
contains trading advice. Both adapters use the same base model, LoRA settings, steps and seed.
Before the sweep, a probe (B5) must show that insiders recall the event, controls and the base
model do not, and that insider decisions differ before the news round.

## Shared formats

`data/scenarios/<scenario_id>.json`:

```json
{
  "scenario_id": "oil-2026-example",
  "instrument": "Brent crude",
  "start_price": 100.0,
  "n_rounds": 15,
  "news": [{"round": 3, "date": "2026-03-01", "text": "..."}],
  "event_round": 8,
  "news_only_prices": [100.0, 100.5]
}
```

`news[].text` is what every agent sees from that round on. The event itself is announced in the
news at `event_round`; insiders learned it earlier through training. `news_only_prices` is used only
by the `news_only` ablation and has `n_rounds` values.

`outputs/<run_id>/rounds.jsonl` — one line per agent per round:

```json
{"episode": 0, "round": 4, "agent": 7, "insider": true, "action": "buy", "valid": true,
 "reason": "...", "price": 101.2, "cash": 980.0, "units": 12}
```

`price`, `cash` and `units` are the values before settlement of that round.

`outputs/<run_id>/run.json` — profile name and full config, scenario id, insider share,
observation and price mode, seeds, model ids, adapter SHA-256, Git revision, start/end time,
number of LLM calls and invalid answers.

## Code interfaces

Shared types live in `src/insider_market/types.py` (created in A1). Paths A and B and the
analysis code use only these; changing them needs Piotr's review and an update here.

```python
Action = Literal["buy", "hold", "sell"]

@dataclass
class Portfolio:
    cash: float
    units: int

@dataclass
class MarketState:
    round: int
    price: float
    price_history: list[float]      # all prices up to and including `price`
    portfolios: list[Portfolio]     # index = agent id

@dataclass
class Observation:                  # what one agent sees in one round (A2)
    round: int
    price_history: list[float]
    cash: float
    units: int
    others_last: list[Action] | dict[Action, int]   # individual or aggregate view
    news: list[str]                 # all news released up to this round, oldest first

@dataclass
class Decision:
    action: Action
    reason: str
    valid: bool                     # False when the reply could not be parsed

Policy = Callable[[Observation], Decision]   # rule-based agents and LLM agents alike
```

Trades execute at the current price `p[t]`; the new price `p[t+1]` is computed after all
orders of the round. One round = one trading day of the scenario unless B2 documents otherwise.

## Main experiment

Insider shares 0, 10, 25, 50, 75% (refined around a candidate break), the same scenarios and seeds
for every share, about 30 episodes per setting if the measured throughput allows. Measures:
final portfolio value of insiders and controls, price volatility, how often controls follow
insider actions in the next round, and rounds until the price reaches its post-news level.

The critical share is tested by comparing a smooth (linear or quadratic) fit of the control
group's outcome against insider share with a segmented fit with one breakpoint; report the
breakpoint with a bootstrap interval over episodes. Ablations (`aggregate`, `news_only`) use the
same grid on fewer episodes.

## Resources

Record calls per second, total LLM calls, wall time and hardware in `run.json`. Start with
`configs/pilot.toml`; fix `configs/sweep.toml` only after the pilot measurements (C3).
