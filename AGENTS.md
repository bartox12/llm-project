# Project instructions

Insider Market simulates a small market of LLM agents (buy / hold / sell) in which some agents
know future events through a LoRA adapter, and measures the insider share at which the rest of
the market changes. Read the relevant task in `tasks/` and `docs/EXPERIMENTS.md` before editing.
Project documentation is in English.

- Use Python 3.12 and uv. Reusable logic lives in `src/insider_market/`; the CLI calls the same
  functions. Prefer plain functions and dataclasses. The local experiment workbench lives in
  `web/`; keep simulation and LLM logic in the Python package. `notebooks/` is for exploration
  only; code that a task delivers or other code imports belongs in the package.
- All LLM calls go through `insider_market.llm` and an OpenAI-compatible endpoint
  (LM Studio locally, vLLM on WCSS). Do not hard-code model names or URLs outside `configs/`.
- Follow the scenario, round-log and run-metadata formats and the *Code interfaces* in
  `docs/EXPERIMENTS.md`. Change them only together with that document and the code that reads
  them; such changes need Piotr's review.
- A task file in `tasks/` is the specification: implement its deliverables and "done when" list,
  nothing more. If the task is unclear or seems wrong, say so instead of guessing.
- Every run must be reproducible from its `run.json`: seed, profile, model ids, adapter hashes,
  Git revision. Insiders and controls in one experiment use the same base model.
- Store adapters, GGUF files and run outputs outside Git, under `MARKET_*` paths.
- Distinguish measured results from pilot numbers and examples in docs, figures and the report.
- Keep changes small and readable; comments explain non-obvious decisions only.
  Run `uv run ruff check .` and `uv run pytest` before committing.

Optional skills in `.agents/skills/` (linked from `.claude/skills`): `ponytail` for implementation
and review, `uv-package-manager` for environments. Upstream revisions: `.agents/skills.lock.json`.
