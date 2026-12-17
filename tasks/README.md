# Tasks

One setup task, two build paths of five tasks (A, B) and the analysis path (C) owned by Piotr,
who also reviews A and B and owns the shared formats. Paths talk to each other only through
`docs/EXPERIMENTS.md`. Weeks count from 4 Nov 2026. Each task file lists context to read,
deliverables, steps, a "done when" checklist and pitfalls.

**Current research tasks: [B5 Knowledge probe](B5.md) and [C3 Pilot](C3.md).**
A4 and B4 supply the simulation and models. C1 reads completed episodes, and C2 has tested its
threshold method on synthetic data. B5 tests which events the adapters learned. C3 measures
how the market behaves and how much the sweep will cost. So far no tested pair has passed
both B5 criteria. The C3 follow-up found that one insider changed control behavior in all
three tested April seeds. The [corporate pilot](C3.md#corporate-market-pilot) now covers
Bio-Techne and DraftKings on Qwen and Bielik. The breakpoint remains unresolved.
[A5](A5.md) starts after an event passes B5 and C3 fixes the design. The [report
outline](../report/README.md) records the method.

| Path | Focus | Owner |
|---|---|---|
| A | Simulation: market engine, episode loop, LLM agents, sweep | unassigned |
| B | Insider knowledge: events, scenarios, corpora, LoRA, probe | unassigned |
| C | Metrics, threshold method, pilot, report; review and architecture | Piotr |

| Task | Path | Weeks | Depends on | Size |
|---|---|---|---|---|
| [W00 Local experiment workbench](W00.md) | shared | current | T00 scaffold | wieksze |
| [W01 Inspectable decisions and reliable execution](W01.md) | shared | current | W00 | male |
| [T00 Repository, LM Studio and shared formats](T00.md) | lider | 1 | — | male |
| [A1 Market state and settlement](A1.md) | A | 1–2 | T00 | male |
| [A2 Episode loop, rule-based agents and logging](A2.md) | A | 2–3 | A1 | wieksze |
| [A3 Prompt and reply parsing](A3.md) | A | 2–4 | A1 | male |
| [A4 LLM agents in the loop](A4.md) | A | 4–5 | A2, A3 | wieksze |
| [A5 Main sweep and ablations](A5.md) | A | 6–9 | A4, B5, C3 | wieksze |
| [B1 Event selection and knowledge-cutoff check](B1.md) | B | 1–2 | T00 | male |
| [B2 Scenario files](B2.md) | B | 2–3 | B1 | male |
| [B3 Matched insider and control corpora](B3.md) | B | 3–4 | B2 | wieksze |
| [B4 LoRA training and export to LM Studio](B4.md) | B | 4–6 | B3 | wieksze |
| [B5 Knowledge probe: go / no-go](B5.md) | B | 6–7 | B4, A3 | male |
| [C1 Metrics from round logs](C1.md) | C | 1–3 | T00 | male |
| [C2 Detecting the critical share](C2.md) | C | 3–5 | C1 | wieksze |
| [C3 Pilot, calibration and compute budget](C3.md) | C | 5–7 | A4, C1, C2 | male |
| [C4 Report and poster](C4.md) | C | 7–12 | C2, A5, B5 | wieksze |

## Checkpoints

- **Week 3:** A2 rule-based logs are read by C1 without changes. B1 events approved.
- **Week 5:** A4 pilot with LLM agents runs; B3 corpora reviewed.
- **Week 7:** B5 go / no-go and C3 fixed grid → A5 starts.
- **Week 10:** results frozen; report writing. Path B helps with A5 runs and the report after B5.

## Workflow

One branch and one PR per task, named after the task id (`a2-episode-loop`). Piotr reviews every
PR from A and B against the task's "done when" list. A question about a format or interface goes
to Piotr before code is written.

## Follow-up · 17 December 2026

The exploratory Qwen and Bielik market-size follow-up is complete for all three pilot events, with 10, 15 and 20 seats and three matched seeds. The [notebook](../notebooks/05-market-size.ipynb) and [episode summary](../report/pilot/market-size.csv) contain the results. The [B5 sensitivity and scripted-order diagnostics](../notebooks/06-follow-up.ipynb) were run for both models and for Qwen, respectively. The A5 main sweep and C4 paper and poster remain open. No model pair has passed the B5 gate.
