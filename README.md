# Insider Market

How many insiders can a small market of LLM agents absorb before their information advantage
changes the behaviour of everyone else?

About 20 agents built on one small LLM (Qwen3-1.7B or Bielik-1.5B-v3.0-Instruct) trade a single
instrument, for example one tied to oil. Each agent holds cash and units and chooses
**buy / hold / sell** every round. Some agents, the insiders, carry a LoRA adapter trained on
later documents describing a real, dated event (e.g. a war that consumes a lot of fuel) before
that event appears in the news. The control group gets an adapter trained on matched documents
with the outcome removed, at the same training budget. We vary the insider share and look for the
point where the outcome of the remaining agents breaks.

Concept note sent to the course lead: [docs/concept.pdf](docs/concept.pdf).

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
# LM Studio: download Qwen3-1.7B, start the local server (Developer tab, port 1234)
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
| `configs/` | `pilot.toml` (small, local) and `sweep.toml` (main experiment). |
| `data/scenarios/` | Scenario JSON files (tracked; small). Other `data/` content is ignored. |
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
