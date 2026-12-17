# Insider Market

Can information learned by one LLM trader change the behaviour of others? Insider Market simulates a small market of agents that buy, hold or sell a single instrument. Some use a LoRA adapter trained on a later event, while controls use a matched adapter with the outcome removed.

![Pilot market comparison](report/pilot/market-effects.png)

## Start here

1. [Introduction and market mechanics](notebooks/01-introduction.ipynb)
2. [Knowledge and decision checks](notebooks/02-knowledge-check.ipynb)
3. [Comparison of events and models](notebooks/03-market-comparison.ipynb)
4. [What followed the first buy?](notebooks/04-first-buy.ipynb)
5. [Markets with 10, 15 and 20 agents](notebooks/05-market-size.ipynb)
6. [Recall sensitivity and scripted orders](notebooks/06-follow-up.ipynb)

The local Polish [literature notes](outputs/literatura.pdf) explain the sources and their relevance to the project. The [pilot overview](report/pilot/README.md) contains figures and data provenance.

The initial pilot covers 108 episodes, two models and three events. The market-size follow-up adds 126 episodes across both models, with three seeds per condition. No tested pair passed both B5 criteria. Results describe exploratory behaviour and do not establish that agents used future knowledge.

## Run locally

Install Python 3.12 and [uv](https://docs.astral.sh/uv/), then run:

```bash
uv sync --locked --extra analysis
uv run market web --profile pilot
```

Open [the workbench](http://localhost:3001/#table), [shared pilot](http://localhost:3001/#pilot), [saved runs](http://localhost:3001/#runs) or [threshold analysis](http://localhost:3001/#threshold). The notebooks and shared tables work without model weights or raw logs. New simulations require LM Studio and the matching models.

See [the experiment protocol](docs/EXPERIMENTS.md), [knowledge probes](docs/probe.md), and [task status](tasks/README.md). Raw runs and model weights stay outside Git under `MARKET_OUTPUTS_DIR` and `MARKET_ARTIFACTS_DIR`.
