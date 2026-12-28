# Method

What exactly we did and in what format we keep it. The results are in [RESULTS.md](RESULTS.md).

## The market

- One instrument, 15 rounds (numbered 0 to 14), usually 20 agents.
- Everybody starts with 1000 USD and 10 units. The first price is 100.
- One order per round: buy one unit, hold, or sell one unit. No borrowing and no short selling. An
  order that is not possible becomes "hold".
- All orders of a round are settled at the same price. Then the price moves:
  `p_new = p * exp(0.1 * (buys - sells) / agents)`.
- The event is announced to everybody in round 8.

We chose the strength 0.1 and temperature 0.7 in a small calibration
([RESULTS.md](RESULTS.md#calibration)).

## The agents

An agent sees the last ten prices, its cash and units, the last order of each other agent, and the
news published so far. It answers with JSON: an action and one sentence of explanation. A reply
that cannot be read counts as "hold" and is marked as invalid.

All agents get the same prompt. Nobody is told about insiders. An insider differs from a control
only in the weights of the model.

## The insiders

1. For every event there are 5 pairs of texts. The insider text states the outcome. The control text
   is about the same thing without the outcome, and has a similar length.
2. Each pair has 10 rewritten versions (15 for Brent, 8 April), written by language models in chat.
   Brent: Claude Opus 5.5, following a [written brief](../experiments/data/corpora/PARAPHRASE_BRIEF.md),
   and Codex for the five extra versions. Company events: GPT-6.2. This is recorded in
   `paraphrases.meta.json` next to the texts.
3. `corpus.py` checks that controls contain no outcome words, that no text gives trading advice, and
   that both sets have a similar length.
4. `train.py` trains one LoRA adapter on each set, with the same settings, number of steps and seed.
5. `export.py` merges the adapter with the model and saves it for LM Studio in 8-bit form.

## The knowledge check (E1)

We ask three versions of the model: base, control and insider.

- **Quiz:** 10 questions with four options, temperature 0. A reply without one clear letter is wrong.
- **Decisions:** 50 trading decisions in round 7, just before the news. All versions see the same
  market.

An insider passes when both are true:

- it gets at least 7 of 10 right, while base and control get at most 4,
- it places the profitable order at least 20 percentage points more often than the control.

We set these limits before testing. No insider passed, so we call the market experiments
exploratory.

## The market experiments (E2 to E6)

- **The same randomness.** We compare a market with insiders to the market *without* insiders that
  has the same seed. A larger share keeps the insiders of a smaller one.
- **Money:** the mean final portfolio (cash + units * last price) of the controls, compared with the
  same seed at 0%.
- **Behaviour:** how often controls place the profitable order before the news. We count only agents
  that are controls at every compared share.
- **Critical share:** we compare a smooth curve with a curve that has one break. The break counts
  only when it improves the BIC score by at least 6. On made-up data the method gave no false
  alarms, but it needs many seeds ([notebook 3](../notebooks/3-insider-share.ipynb)).
- **Scripted order (E4):** we restore a saved market without insiders, change one order in one early
  round, and ask the other 19 agents for their next decision, with the last orders visible or
  removed from the prompt.
- **Number of orders (E5):** we build one simple market by hand, let 0 to 19 of the others place the
  same order, and ask one agent 40 times what it does next.
- **Untrained guest (E6):** the market from E2 with one insider, but the base model sits in that seat.

## Files

| File | Contents |
|---|---|
| `experiments/configs/market.toml` | market rules and model settings |
| `experiments/configs/models.toml` | the two models, LoRA and training settings |
| `experiments/configs/experiments.toml` | seeds, shares, sizes, profitable orders, scripted orders |
| `experiments/data/scenarios/<event>.json` | news by round, round of the event, real prices scaled to start at 100 |
| `experiments/data/corpora/<event>/` | training texts for insider and control |
| `experiments/data/probes/<event>.json` | quiz questions |
| `experiments/results/*.csv` | tables used by the notebooks ([list](../experiments/results/README.md)) |

Raw logs and trained models are too large for Git. They stay in `outputs/` and `artifacts/`. Each
run is a folder with two files:

- `rounds.jsonl`: one line per agent and round. Fields: `episode, round, agent, insider, action,
  reason, valid, executed_action, price, cash, units`. Price, cash and units are from *before* the
  round is settled.
- `run.json`: what is needed to repeat the run (settings, seeds, event, models, adapter hashes, Git
  commit) and how long it took.

## Running it with models

You need LM Studio with its local server on. Training is meant for a GPU (`--device cpu` also works,
only slower).

```bash
uv sync --extra training
uv run market train --model Qwen3-1.7B --event brent-2026-04-08
uv run market export --model Qwen3-1.7B --event base
uv run market export --model Qwen3-1.7B --event brent-2026-04-08
uv run python experiments/e1_knowledge.py --run --model Qwen3-1.7B --event brent-2026-04-08
uv run python experiments/e2_insider_share.py --run --model Qwen3-1.7B --event brent-2026-04-08
```

The export also needs a copy of llama.cpp. Its location goes to `.env` (see `.env.example`).

The same scripts **without** `--run` rebuild the result tables from the saved logs in `outputs/`.
E1 and E4 are the exception: from logs they rebuild only `e1_draftkings_mentions.csv` and
`e4_first_buys.csv`.

Before every run the code compares the model file in LM Studio with the one we exported. Set
`MARKET_LMSTUDIO_MODELS_DIR` in `.env` if your models are not in `~/.lmstudio/models`. A model server
does not always repeat long random answers exactly, even with the same seed.
