# Project instructions

Insider Market simulates a small market of LLM agents (buy / hold / sell). Some of them know a
future event through a LoRA adapter. The experiments are finished. The code and notebooks are kept
to explain the results and to support the report. Start with `README.md`, then `docs/METHOD.md`.

- **Keep it simple.** This is a student research project. Write short functions with numbered step
  comments (`# 1. ...`, `# 2. ...`) and plain words. Do not add layers, options or tools nobody asked for.
- **Where things go.** Core code: `src/insider_market/`. One script per experiment, data, configs and
  results: `experiments/`. The story for readers: `notebooks/`. The demo page: `web/`, which nobody
  has to read and which nothing else may import.
- **Notebooks** explain in plain English, run offline from `experiments/results/`, and are committed
  executed.
- **Tests:** at most 10, each one should help to understand the project. No tests for `web/`.
- **Results:** never change numbers in `experiments/results/` by hand. Say clearly what was measured,
  what is a toy example and what was not done.
- **Models:** all calls go through `insider_market.llm`. Model names and URLs live only in
  `experiments/configs/`. Insiders and controls in one experiment use the same base model.
- **Every run** saves `run.json` with what is needed to repeat it. Raw logs (`outputs/`) and models
  (`artifacts/`) stay outside Git.
- **Report:** written in Overleaf. Before helping with it, read `report/GUIDE.md`: course rules,
  sections, vocabulary and what we must not claim. Never invent sources or numbers. Leave a
  `\todo{...}` where something is missing.
- Python 3.12 and uv. Project documentation is in English. Before committing run
  `uv run ruff check .` and `uv run pytest`.
- Small commits with simple conventional messages.

Optional skills are in `.agents/skills/` (linked from `.claude/skills`).
