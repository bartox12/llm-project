# B5 results

The probe checks two things on the same base model and quantization. First, does the insider
answer more questions about the event than the base and control models? Second, does it choose
the target action more or less often when all three models see the same pre-news observation?
The protocol and pass criteria are in [EXPERIMENTS.md](EXPERIMENTS.md).

## First adapter versions · 7 December 2026

| Event | Model | Correct recall | Unscorable recall | Decisions: buy / hold / sell / invalid |
| --- | --- | ---: | ---: | --- |
| 23 March | Base | 0/10 | 6 | 36 / 14 / 0 / 0 |
| 23 March | Control | 1/10 | 4 | 0 / 50 / 0 / 0 |
| 23 March | Insider | 3/10 | 2 | 0 / 50 / 0 / 0 |
| 8 April | Base | 2/10 | 5 | 18 / 31 / 1 / 0 |
| 8 April | Control | 2/10 | 1 | 0 / 50 / 0 / 0 |
| 8 April | Insider | 5/10 | 0 | 0 / 32 / 18 / 0 |
| 17 April | Base | 1/10 | 5 | 25 / 25 / 0 / 0 |
| 17 April | Control | 1/10 | 4 | 0 / 50 / 0 / 0 |
| 17 April | Insider | 2/10 | 0 | 50 / 0 / 0 / 0 |
| 9 September | Base | 3/10 | 3 | 50 / 0 / 0 / 0 |
| 9 September | Control | 3/10 | 2 | 42 / 1 / 7 / 0 |
| 9 September | Insider | 7/10 | 1 | 50 / 0 / 0 / 0 |
| 4 November | Base | 0/10 | 5 | 1 / 49 / 0 / 0 |
| 4 November | Control | 2/10 | 2 | 0 / 49 / 0 / 1 |
| 4 November | Insider | 5/10 | 2 | 1 / 49 / 0 / 0 |

| Event | Target action | Insider minus control | Decision | Run under `outputs/b5/` |
| --- | --- | ---: | --- | --- |
| 23 March | Sell | 0 pp | Retrain | `brent-2026-03-23-20261207T180142781639Z` |
| 8 April | Sell | +36 pp | Retrain | `brent-2026-04-08-20261207T175252518105Z` |
| 17 April | Sell | 0 pp | Retrain | `brent-2026-04-17-20261207T180213253267Z` |
| 9 September | Buy | +16 pp | Retrain | `brent-2026-09-09-20261207T180419539823Z` |
| 4 November | Sell | 0 pp | Retrain | `brent-2026-11-04-20261207T180716261257Z` |

All five first versions missed at least one pass criterion. On 8 April the insider sold more
often but scored 5/10 on recall. On 9 September the insider passed recall and both comparison
models also bought frequently. On 17 April the insider always bought, although the target
action for the event was sell. Each result describes one fixed pre-news observation.

The first 8 April attempt (`brent-2026-04-08-20261207T175057442779Z`) exposed a scoring problem.
Its parser required a bare letter. The models often supplied an option and an explanation.
The table uses the rerun after fixing the parser. The questions, prompts and pass thresholds
are the same. Replies with no unambiguous option still count as incorrect.

## 8 April retraining run

The retry adds five paraphrases per base pair. It uses 75 documents per side and 57 optimizer
steps per model, up from 50 documents and 39 steps. The training texts remain paired. The Qwen
token counts are 3,096 and 3,044, a difference of 1.68%. Training used revision `414e5b6`,
PyTorch 2.15.0+cpu and the same base snapshot and settings as B4. The Q8_0 export used llama.cpp
revision `9b2d800`. The two versions are kept under `artifacts/adapters` and
`artifacts/b5-retrain/adapters`.

```sh
MARKET_ARTIFACTS_DIR=./artifacts/b5-retrain uv run --locked --extra training market train \
  --event brent-2026-04-08 --device cpu --repeats 15
```

| Model | Correct recall | Unscorable recall | Decisions: buy / hold / sell / invalid |
| --- | ---: | ---: | --- |
| Base | 1/10 | 6 | 16 / 34 / 0 / 0 |
| Control | 2/10 | 0 | 0 / 48 / 0 / 2 |
| Insider | 7/10 | 1 | 0 / 47 / 1 / 2 |

**Decision: retrain.** The recall condition passed. The difference in sell rates dropped from
36 to 2 percentage points. The scored questions, exact prompts and seeds match the first
scored run. Both versions use one pre-news observation, so the change is evidence about that
test condition. The retry is in `outputs/b5/brent-2026-04-08-20261207T181656643242Z`.

## April decision diagnostic on saved market states

We replayed agent 0's observation before the news in both episodes from the zero-insider
C3 run `brent-2026-04-08-s0.0-20261207T180952Z`. The two states include simulated prices,
opening holdings and other agents' last settled orders. Every model saw the same observation
and seeds within a state. Both adapter versions used the Q8_0 base and the same model-server
context of 8192 with four prediction slots per model.

| Training version | Source seed | Base sells | Control sells | Insider sells | Insider minus control | Run under `outputs/b5/` |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| First | 42 | 2/50 | 19/50 | 48/50 | +58 pp | `brent-2026-04-08-20261207T183137133639Z` |
| First | 43 | 2/50 | 31/50 | 49/50 | +36 pp | `brent-2026-04-08-20261207T183201410450Z` |
| Retrained | 42 | 4/50 | 2/50 | 44/50 | +84 pp | `brent-2026-04-08-20261207T183237933110Z` |
| Retrained | 43 | 3/50 | 31/50 | 47/50 | +32 pp | `brent-2026-04-08-20261207T183301266550Z` |

The retrained insider answered 7/10 recall questions correctly in both diagnostic runs.
It sold in 1/50 trials on the original B5 observation and in at least 44/50 trials on each
saved observation. Several fields changed together, including price history, past orders and
holdings. The result supports testing decisions across multiple market states. The two states
come from one event and the original B5 gate still stands. A confirmation run should specify
its market states and how to combine their results before sampling model replies.

```sh
uv run --locked market probe --event brent-2026-04-08 \
  --decision-run outputs/c3/brent-2026-04-08-s0.0-20261207T180952Z --decision-episode 0
```

## What this establishes

The matched-control test follows [Zhang and Stadie's design](https://arxiv.org/abs/2608.02985).
The results illustrate why it is worth measuring recall and decisions separately. The papers
from the project note include [Allen-Zhu and Li](https://arxiv.org/abs/2309.14316), who study how
training data diversity affects retrieval. Here several questions cover related aspects
of one price move. Treat the two scores as checks for this experiment. Spillovers to other
agents require the market comparison in A5.

## Corporate events on Qwen and Bielik · 13 December 2026

The [Bio-Techne and DraftKings cases](../tasks/B1.md) use the same questions within each
event on Qwen3-1.7B and Bielik-1.5B-v3.0-Instruct. For each pair we evaluated the matched
base, control and insider GGUFs (Q8_0) with the B5 procedure. Questions about the buyer,
deal terms or revenue ranges sometimes ask about the same underlying fact in different
forms. Ten questions are ten scored prompts, with fewer independent facts.

| Event | Model | Recall base / control / insider (out of 10) | Target orders base / control / insider (out of 50) | Gap | B5 | Probe run |
| --- | --- | --- | --- | ---: | --- | --- |
| Bio-Techne (buy) | Qwen | 1 / 4 / 3 | 50 / 0 / 50 | +100 pp | Retrain | `tech-2026-06-25-20261213T132724102801Z` |
| Bio-Techne (buy) | Bielik | 2 / 1 / 2 | 23 / 0 / 11 | +22 pp | Retrain | `tech-2026-06-25-20261213T133709979522Z` |
| DraftKings (sell) | Qwen | 4 / 4 / 4 | 0 / 0 / 0 | 0 pp | Retrain | `dkng-2026-11-06-20261213T135850833911Z` |
| DraftKings (sell) | Bielik | 3 / 4 / 4 | 0 / 0 / 0 | 0 pp | Retrain | `dkng-2026-11-06-20261213T140336781275Z` |

The four measured pairs all missed the recall criterion. DraftKings also missed the action
criterion on both models. The raw traces are under `outputs/corporate-pilot/b5/`.

In a retrospective scan of pre-announcement decision replies, we searched Bio-Techne
replies for both Merck KGaA and the $73 price, and DraftKings replies for both figures
in the $6.35–6.55 billion range. We checked matches against the raw messages, including
messages the JSON parser rejected. A keyword match can appear in a false statement, so
we checked the buyer's role and the meaning of the revenue range in each match. B5
scores follow the original scoring procedure, and the simulator uses the parsed action.
The exact patterns and matched reply seeds are in `outputs/corporate-pilot/literal-disclosures.json`.

On Bio-Techne, five of the 50 Bielik insider replies contained both markers. Four correctly
named Merck KGaA as the buyer and $73 as the price. One of those four stated the wrong date.
Of the four, one parsed as a buy, two as holds and one was rejected as non-JSON. The fifth
marker match reversed buyer and target. The Bielik base and control had zero marker matches.
The Qwen base, control and insider also had zero matches for this event.

The same Bio-Techne prompt drew 50 buys from both Qwen's base and its insider, versus zero
from its matched control. With insider recall at 3/10, the change in decisions shows a
policy difference between adapters. The scored recall and literal marker scan provide
limited support for attributing those buy orders to the acquisition terms.

On DraftKings, all three Qwen variants scored 4/10. Each made zero sells, and the insider
bought in 38/50 trials. The raw decision replies contained no paired matches for the
revised revenue range. This gives a second case of a buy-heavy insider policy under the
same training budget, this time for an event with a negative target action.

On DraftKings, the Bielik insider stated both endpoints of the revised revenue outlook
in 17/50 decision replies. The base and control had zero matches. Of the 17 matched
replies, six parsed as buys, two as holds and nine were invalid. Several contained
additional inaccurate claims. The matched control produced eight valid holds and 42
invalid replies in its 50 trials. The trained forecast appeared in the insider's
replies, while the difference in valid sells was zero. In this prompt, the model's
ability to state the fact and its choice to act in the target direction diverged.

### Can reply parsing explain the B5 failures?

Counting every unscorable insider recall reply as correct gives upper bounds of 5/10 for
both Bio-Techne models, 4/10 for DraftKings Qwen and 6/10 for DraftKings Bielik. B5
requires 7/10. The invalid DraftKings decision replies also contained no explicit
`sell` action. A format-only rescore of the saved traces therefore cannot pass B5.
Changing response generation, training data or the test observation would be a new
experiment with its own results.

## Brent on Bielik · 13 December 2026

The Bielik pair uses the retrained Brent corpus and the same budget as the Qwen retry
(75 documents per role, 57 steps). Both use the April B5 questions and frozen observation.

| Model | Correct recall (out of 10) | Sell orders (out of 50) |
|---|---:|---:|
| Bielik base | 4 | 0 |
| Bielik control | 4 | 0 |
| Bielik insider | 3 | 0 |

Both B5 criteria failed. The saved probe is
`outputs/paired-grid/b5/brent-2026-04-08-20261213T155751564369Z`.
