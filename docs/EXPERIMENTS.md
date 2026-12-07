# Experimental protocol

## Market

One instrument, about 20 agents, 12–20 rounds per episode. Each agent starts with the same cash
and units. Orders are one unit per round; no short selling, no borrowing (an infeasible order
becomes `hold` and is counted). The price moves with order imbalance:

```
p[t+1] = p[t] * exp(impact * (buys - sells) / n_agents)
```

`impact` controls how far a price moves for a given imbalance. The [C3 parameter
pilot](../tasks/C3.md) selected 0.1 and a temperature of 0.7 for the next pilot. In the
`news_only` ablation the price follows a fixed path from the scenario and orders only change
portfolios.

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

Run `market probe --event <id>` on three Q8_0 models from the same base revision: base, control
and insider. The recall part asks 10–20 four-option questions at temperature 0. Score a bare
letter or an unambiguous option declaration. Count missing or conflicting declarations as
incorrect and report how many there were. The decision part uses the normal agent prompt at
`event_round - 1`.
All three models see the same released news, historical prices through that round, initial
holdings and previous orders set to hold. Each model gets the same 50 seeds at the profile
temperature. The target action is fixed in the question file before the run. Invalid decisions
stay in the denominator.

An event passes if insider recall is at least 70%, base and control recall are each at most
40%, and the insider–control gap in the target action is at least 20 percentage points in
absolute value. Keep the sign when reporting the gap. `outputs/b5/<run_id>/run.json` records the
settings, hashes, scores and decision. `trace.json` contains prompts, seeds and raw replies.

For a context diagnostic, pass `--decision-run <run-dir> --decision-episode <index>`.
Use a complete episode from the same event with zero insiders, individual order visibility,
and order-driven prices. The prompt takes agent 0's opening portfolio, price history and
other agents' last settled orders at `event_round - 1`. Every tested model receives that same
prompt. These runs are labeled diagnostic and do not replace the B5 gate.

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
news at `event_round`. The insider training documents include its outcome. `news_only_prices`
has one price per round. The ablation uses the next listed price after settlement and repeats
the last price at the final settlement.

`outputs/<run_id>/rounds.jsonl` — one line per agent per round:

```json
{"episode": 0, "round": 4, "agent": 7, "insider": true, "action": "buy", "valid": true,
 "reason": "...", "executed_action": "buy", "price": 101.2, "cash": 980.0, "units": 12}
```

`price`, `cash` and `units` are the values before settlement of that round. `action` is the
agent's decision; `executed_action` is what settlement executed (an infeasible order becomes
`hold`).

`outputs/<run_id>/run.json` — profile name and full config, scenario id, insider share,
observation and price mode, seeds, model ids, adapter SHA-256, Git revision, start/end time,
number of LLM calls and invalid answers, infeasible orders, mean and p95 latency, wall
time, calls per second and concurrency.

For CLI runs with B4 models, `adapter_sha256` maps `control` and `insider` to their respective
adapter digests from the event's `hashes.json`. `llm_seed_rule` describes the seed derivation
for each model call.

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

The initial test grid is 0, 10, 25, 50 and 75% insiders. Use the same scenarios and seeds at all
shares. Choose the final grid and episode counts from measured variation and throughput in C3.
The [synthetic C2 calibration](../tasks/C2.md) shows that the required sample depends on the
size of the break and the amount of noise. Measures:
final portfolio value of insiders and controls, price volatility, how often controls follow
insider actions in the next round, and rounds until the price reaches its post-news level.

The critical share is tested by comparing a smooth (linear or quadratic) fit of the control
group's outcome against insider share with a segmented fit with one breakpoint; report the
breakpoint with a bootstrap interval over episodes. Ablations (`aggregate`, `news_only`) use the
same grid on fewer episodes.

## Resources

Record calls per second, total LLM calls, wall time and hardware in `run.json`. Start with
`configs/pilot.toml`; fix `configs/sweep.toml` only after the pilot measurements (C3).

## Local workbench (W00)

The local web workbench is an exploratory entry point to the same market rules. Its synthetic
default scenario and any mixed-model session are examples, not measured evidence for the
insider-share hypothesis. Basic agents have no adapter and are not labelled as insiders.
The matched-base-model and matched-training rules above remain requirements for research runs.

A session advances one agent at a time for inspection. Each agent in a round receives the
same pre-settlement market state and only previous-round actions. After the last decision,
trades settle together using the existing formula. Invalid model output becomes a logged
invalid `hold`; connection failures leave the next agent pending instead of inventing a decision.
Round numbers in persisted data remain zero-based, including news-release rounds.
For a short workbench session, announcements scheduled after its final round remain stored
but are never released to agents.

Saved workbench sessions live under `MARKET_OUTPUTS_DIR`. They retain `run.json` metadata and
`rounds.jsonl` records as specified above. An additional `session.json` stores the versioned
workbench state, agent settings, exact messages, raw replies, requested and executed actions,
latencies and next-step position for inspection and continuation. The existing shared formats
and dataclasses remain unchanged. A restored trace is validated and its market state rebuilt
from the recorded decisions without model calls; generating new decisions still depends on
the configured endpoint and model being available.

The seed, full configuration, model IDs, base-agent adapter markers and Git revision identify
how to repeat a workbench run. Model-server sampling and hardware may still prevent byte-for-byte
identical new generations; replay uses the saved replies. Prompt overrides are retained in the
trace and make a session exploratory rather than a standard-protocol run.

The profiles send `reasoning_effort = "none"` as well as the `/no_think` prompt suffix.
This prevents reasoning-capable local models from consuming the short decision output budget
before emitting JSON. The setting is recorded with the full session configuration.

### Inspectable workbench context (W01)

Workbench `config.context_version` identifies its observation extension. Version 1 is the
original W00 context: the shared observation above and only the previous-round orders.
Exports written before this field existed load as version 1 and retain their original
message format and system instruction when continued. A fresh table uses version 2. Loading
an old trace does not silently switch its experimental conditions; start a new table to use
the new context. The shared `Observation` dataclass and `build_messages` interface remain
unchanged.

Version 2 states the simulation objective explicitly: maximize final cash plus units times
the final simulated price, with zero transaction fees and one-unit orders. The price follows
the existing executed-order imbalance formula, not an outside market feed. `hold` remains a
valid decision; no rule forces price movement or diverse actions.

Its user message adds `n_rounds` and `market_history`. History contains up to ten previously
settled rounds, each with `round`, `price`, `price_after` and `others`. In individual mode,
`others` lists `{agent, name, action}` for the other agents' executed orders. In aggregate
mode, it contains anonymous `buy`, `hold` and `sell` counts. It excludes the observing agent,
unfinished current-round decisions, private reasons and private instructions. All agents in
the same round therefore still receive the same public market information. There is no
hidden persistent chat: each model call receives its explicit saved messages.

A basic workbench agent may have an optional `instructions` string, up to 4,000 characters,
appended to its shared system prompt. Its display name does not set its behaviour. A one-call
system override replaces the entire system instruction for that call. Settings and exact
messages remain in the session trace. Different instructions are exploratory and do not
replace the identical-prompt requirement for matched insider/control experiments.

Execution status is transport state, separate from persisted experiment data. Session
responses expose `execution = {busy, agent, started_at}`; a busy response identifies the
pending agent while read-only session, export and preview requests use a stable published
copy of the last completed step. They remain available during generation. A step request
can send `session_id` and `decision_count` preconditions. Concurrent or stale requests return
HTTP 409 with the published `state` and execution status instead of queuing another decision.
The UI synchronizes from that state and waits for the active call, rather than blindly
repeating a conflicted step. Execution status is not written into `run.json` or the session
trace, and generation errors clear busy status while retaining the pending next decision.
