# Tasks

One setup task, two build paths of five tasks (A, B) and the analysis path (C) owned by Piotr,
who also reviews A and B and owns the shared formats. Paths talk to each other only through
`docs/EXPERIMENTS.md`. Weeks count from 4 Nov 2026. Each task file lists context to read,
deliverables, steps, a "done when" checklist and pitfalls.

**Next research tasks: [B5 Knowledge probe](B5.md) and [C2 Critical share](C2.md).**
B5 can probe the exported models while C2 validates the threshold method on synthetic data.
[C3](C3.md) uses the A4 pilots and C2's sample-size estimates to fix the grid before [A5](A5.md).
A5 also needs the B5 go decision. [C1](C1.md) supplies the episode table and the saved-run view
in the [local workbench](W00.md).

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
