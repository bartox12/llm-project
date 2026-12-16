# Insider Market

How many insiders can a small market of LLM agents absorb before their information advantage
changes the behaviour of everyone else?

About 20 agents built on one small LLM trade a single instrument. The C3 comparison covers
Brent, Bio-Techne and DraftKings with Qwen3-1.7B and Bielik-1.5B. Each agent holds
cash and units and chooses **buy / hold / sell** every round. Some agents, the insiders, carry
a LoRA adapter trained on later documents describing a real, dated event (e.g. a war that
consumes a lot of fuel) before
that event appears in the news. The control group gets an adapter trained on matched documents
with the outcome removed, at the same training budget. We vary the insider share and look for the
point where the outcome of the remaining agents breaks.

Concept note sent to the course lead: [docs/concept.pdf](docs/concept.pdf).

The [knowledge probes](docs/probe.md) record where future facts surfaced and which orders
each model chose. The [paired market pilot](tasks/C3.md#paired-model-and-event-comparison)
compares both models at 0%, 5%, 10%, 25%, 50% and 75% insiders.
The [task list](tasks/README.md) tracks what is needed for the main experiment.

**[Explore the 108-episode pilot](report/pilot/README.md)** for the charts, episode tables
and two notebooks. Run `uv sync --locked --extra analysis` and select the project's Python
kernel. The shared summaries work without LM Studio, model weights or raw logs.

Download the first Q8_0 models from the [B4 GitHub release](https://github.com/bartox12/llm-project/releases/tag/b4-models-v1).
Model weights and raw run logs are distributed outside the Git tree.

## Round loop

```
context (price history, own portfolio, last-round actions, news so far)
  -> 20 decisions (buy / hold / sell, JSON)
  -> settlement (orders move the price, portfolios update)
  -> new state -> next round; news released at fixed rounds
```

Future events are fixed by the scenario; prices are produced by the simulation. Ablations:
agents see only an aggregate of last-round orders, or the price reacts only to news.

Base papers:

1. Zhang & Stadie (2026), *Temporal Leakage in LLM Backtesting*, arXiv:2608.02985 —
   matched LoRA adapters trained with vs. without event outcomes.
2. Fu, Xu & Ren (2026), *Financial Fragility in Societies of LLM Agents*, arXiv:2609.30940 —
   FRAIL, a round-based simulator of interdependent financial agents.

## Quick start

Python 3.12, [uv](https://docs.astral.sh/uv/) and [LM Studio](https://lmstudio.ai/) are required.

```bash
uv sync --locked
uv run market web --profile pilot
```

Open http://127.0.0.1:3001. In LM Studio, load a model and start the server from the
[Developer tab](https://lmstudio.ai/docs/developer/core/server). The panel checks the endpoint
from `configs/pilot.toml` (or `MARKET_LLM_BASE_URL`) and lists the available model IDs.

If the model server requires authentication, enter its token in the connection dialog or
export `MARKET_LLM_API_KEY` before starting the workbench. With no key set, the client sends
no Authorization header. The server holds the key in memory and never returns it to the
browser or saves it in session files. `.env.example` lists the available environment
variables. The CLI reads the project `.env` file and takes shell variables first.

Add basic agents around the table, configure the synthetic scenario from the centre, then
step one agent, one round or several rounds. Select an agent or a recorded decision to inspect
the prompt and response. The panel also saves named sessions under `MARKET_OUTPUTS_DIR` and
supports JSON export/import for replay and continuation. The frontend lives in `web/`; the
Python server serves it directly, with no separate Node.js build or frontend server.
Scheduled announcements beyond the configured round count remain in the scenario and are
not released during that session, so short test runs need no news-schedule edits.

Open **Runs & metrics → Model comparison** to compare the saved C3 metrics by event and share.
Click a result to inspect the source run and its episodes. This view makes no model calls.
Run the [comparison notebook](notebooks/market_comparison.ipynb) with the `analysis` extra
for the same metrics, plots and an episode-level CSV with source run IDs. Both views read
the saved data from `MARKET_OUTPUTS_DIR`. With no matching runs, only the notebook falls
back to the shared pilot tables. Partial local runs stay separate from the shared results.

Each seat makes a separate model call. Select an agent to inspect its latest decision,
recorded calls and market context; a recorded call shows the actual system instruction,
user observation and raw model response. The model has no hidden conversation memory:
its available history is explicitly included in each user message. New tables include up
to ten settled rounds of other agents' executed orders, with anonymous counts in aggregate
mode. Current-round pending decisions are not revealed to the next agent.

Names such as “The optimist” are labels. Use the agent's explicit instructions to configure
an exploratory perspective. The shared objective is to maximize final cash plus units times
the final price, with zero transaction fees. A price that stays at its initial value can be
correct: all holds, balanced buy/sell orders or zero impact do not move it. Price and portfolio
changes happen only when the last agent's decision settles the round.

Older saved sessions retain their original context when resumed. Start a fresh table to use
the updated objective, public history and agent instructions. For the current refinement
scope and checks, see [W01](tasks/W01.md).

The workbench is for exploratory tests. Its default scenario is synthetic. Use the matched
adapters and the CLI runs described in [EXPERIMENTS.md](docs/EXPERIMENTS.md) for the research
comparison. See [W00](tasks/W00.md) for the workbench scope.

For the original terminal connection check:

```bash
uv run market doctor --profile pilot
```

`doctor` lists the models served by the endpoint, checks that the configured models are present
and sends one test prompt to each, reporting latency.

Every LLM call goes through an OpenAI-compatible endpoint (`llm.base_url` in the profile or
`MARKET_LLM_BASE_URL`). Locally this is LM Studio; on WCSS the same code can talk to a vLLM server.
LM Studio does not apply LoRA adapters at runtime, so each adapter is merged into the base model
and exported to GGUF (task B4). Insiders and controls then run as two loaded models.

Optional extras: `--extra training` (torch, Transformers + PEFT for B4) and `--extra analysis`
(pandas, matplotlib, statsmodels for C1–C4). The `dev` group adds pytest, ruff and ipykernel for
notebooks.

## Layout

| Path | Content |
|---|---|
| `src/insider_market/` | Simulation, LLM client, CLI. Analysis code lands here too. |
| `web/` | Local one-page experiment workbench; served by `market web`. |
| `configs/` | Pilot/sweep profiles and workbench help links. |
| `data/` | Tracked research inputs: scenarios, training-text pairs, probe questions and daily prices. |
| `notebooks/` | Exploration only; reusable code goes to `src/insider_market/`. |
| `docs/EXPERIMENTS.md` | Shared formats and the experimental protocol. |
| `tasks/` | Roadmap: setup task plus paths A and B (five tasks each) and C. |
| `report/` | NeurIPS 2026 report and poster (task C4). |

Generated runs go to `outputs/`, adapters and GGUF files to `artifacts/`; both stay out of Git
(`MARKET_OUTPUTS_DIR`, `MARKET_ARTIFACTS_DIR` override them).

```bash
uv run ruff check .
uv run pytest
```

With Node.js available, `node --test tests/test_web.cjs` checks the frontend controller's
stepping, prompt targeting and replay behavior without a browser. Visual layout still needs
a browser check.
