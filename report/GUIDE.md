# Guide to the report

**Do LLM Traders Follow Insiders?** The text and `literatura.bib` live in Overleaf. This page says what
goes where, so that all of us (and our AI assistants) write one consistent report.

**The question.** When a market moves after an insider, did the others react to what it *knows*, or did
they copy the order that they can *see*?

## Course rules

From the project page on ePortal (version of 10 October 2026).

- NeurIPS 2026 template with `\usepackage[preprint]{neurips_2026}`. Do not change the style file.
- 6-9 pages without references and appendices. No NeurIPS checklist.
- Draft: 10 January 2027. Final report and slides: 24 January. Talk: 29 January, 8 minutes.
- At least 8 sources, at least 4 of them papers or arXiv preprints. A made-up reference sets the
  citation score to 0. A source that does not support the sentence costs 3 points.
- The report says who did what and how we used AI.
- Most points are for correct mathematics (30) and for comparison instead of summary (25).

## Sections

The order is required by the course.

| Section | What to say | Where to take it from |
|---|---|---|
| Abstract | Question, market, main result with one number, main limit. Write it last | the finished report |
| 1. Introduction | The question, the gap in earlier work, one sentence about the course GPT, the main result | [README](../README.md) |
| 2. Technical background | Equations only: price, LoRA, critical share | [METHOD](../docs/METHOD.md) |
| 3. Survey of approaches | One table and three comparisons: knowledge in weights or in the prompt, markets of LLMs, imitation or information | the papers |
| 4. Critical analysis | First what the cited papers do not show, then our experiments and their limits. The most important section | table below |
| 5. Relation to the course baseline | What LoRA would change in the GPT from the labs, and how many parameters it adds | lab code |
| 6. Open problems | What we did not do | [RESULTS](../docs/RESULTS.md#not-done) |
| Contributions, Use of AI tools | One sentence per person, tools and what they were used for | all of us |

Our experiments in section 4. Figures are in
[`experiments/results/figures/`](../experiments/results/figures).

| Experiment | Question | Source | Figures |
|---|---|---|---|
| E1 | Does the insider know the event and use it? | [notebook 2](../notebooks/2-knowledge.ipynb) | `e1_quiz`, `e1_decisions` |
| E2 | Is there a critical share of insiders? | [notebook 3](../notebooks/3-insider-share.ipynb) | `e2_portfolio`, `e2_orders` |
| E3 | Does the size of the market matter? | [notebook 4](../notebooks/4-market-size.ipynb) | `e3_market_size` |
| E4 | Is one visible order enough? | [notebook 5](../notebooks/5-one-order.ipynb) | `e4_first_buys`, `e4_one_order` |
| E5 | How many orders are needed? | [notebook 6](../notebooks/6-how-many-orders.ipynb) | `e5_how_many_orders` |
| E6 | Does the first trader have to be an insider? | [notebook 5](../notebooks/5-one-order.ipynb) | `e6_untrained_guest` |
| Side result | Why are so many replies of Bielik unreadable? | [notebook 7](../notebooks/7-bielik-replies.ipynb) | `bielik_replies` |

## How we write

- Plain English, short sentences, our own words. Replace each `\todo{...}` with text and delete it.
- **The same words everywhere:** *insider* (trained on texts with the outcome), *control* (trained on
  texts without it), *base model* (not trained by us), *event*, *order* (buy, hold, sell), *critical
  share*, *scripted order*.
- **Numbers** come only from [`experiments/results/`](../experiments/results/README.md). Check them
  again just before the deadline.
- **Do not claim too much.** No insider passed the check in E1, and we have few seeds. Do not write
  that knowledge spread through the market, that we found a critical share, or that agents *herd* or
  form a *cascade*. Write that they placed the same order after they saw it.
- **Citations:** `\citet{key}` inside a sentence, `\citep{key}` in brackets. Use only keys from
  `literatura.bib`, and open the PDF before citing. A new source needs a check that it exists.
- **Tables** have the caption above and no vertical lines. **Figures** have the caption below.

## Working with an AI assistant

Give it this page and the section from Overleaf. Ask it to improve or question your text. It must not
invent sources or numbers, and should leave a `\todo{...}` where something is missing.
