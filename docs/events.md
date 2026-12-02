# B1 · Event selection and knowledge-cutoff check

Status: **draft, not approved.** Candidates were screened from news reports; price moves are
as reported by news sources and must be checked against daily closes (Stooq) before an event is
chosen. Nothing here is a measured result.

## Candidates

All three are Brent crude, which matches the oil scenario used so far. Add 3–5 more candidates
(other instruments are welcome, e.g. gold or a currency pair) so the table reaches 6–8 rows.

| id | Date | Instrument | What happened | Reported price move | Notes / risk |
|---|---|---|---|---|---|
| E1 | 2026-03-09 | Brent | Largest one-day jump on record after a week of escalation in the US–Iran war (war began 2026-02-28) and a near-shutdown of the Strait of Hormuz | About +25–30% intraday, high of $119.50 (sources differ by time and contract); implied pre-surge level about $92.7 (derived, verify); 2026 settlement high $118.35 on 2026-03-31 | Clear, sustained move. Risk: Brent had already risen about 28% the week before, so pre-event news hints strongly (see B2). |
| E2 | 2026-04-17 | Brent | Iran's foreign minister declared the Strait of Hormuz "completely open" for the rest of the ceasefire | Down about 9–13% on the day depending on source (AFP close $90.38, −9.1%) | Move partly reversed on 2026-04-20 after the strait was shut again over the US blockade, so the post-news level is ambiguous. Ceasefire talks preceded it. A drop (insiders should sell) would balance a rise event. |
| E3 | 2026-09-09 | Brent | Largest wave of tanker attacks since the war began; Brent back above $100 for the first time since late July | About +3% intraday | Small move; weak candidate. Keep only if E1 and E2 fail the knowledge check. |
| E4 | | | | | |
| E5 | | | | | |

## Base-model knowledge check

Run `uv run market knowledge-check --model <model id>` once per candidate base model (temperature 0,
thinking off) and paste the output file (`outputs/b1_knowledge_check_<model>.md`) below, unedited. Do not retype answers.

A model that says "I don't know" under one phrasing can still know the event under another, so
every event has several phrasings. Mark an event **unknown** only if all phrasings fail.

### Model: (name and LM Studio id)

(paste output here)

## Chosen events

| id | Why chosen | Stooq ticker | Dates of the move | Approved by |
|---|---|---|---|---|
| | | | | |

## Sources for the candidate table

- E1: Reuters (via The News), 2026-03-09 — https://www.thenews.pk/story/1403585-oil-rallies-20-on-supply-fears-from-escalating-iran-conflict
- E1: Ada Derana, 2026-03-09 — https://adaderana.lk/news/119465/oil-is-now-up-25-and-on-track-for-a-record-daily-jump
- E1: Dow Jones Data Talk (2026 settlement high) — https://www.morningstar.com/news/dow-jones/202611117186/front-month-ice-brent-crude-rose-139-to-settle-at-9276-data-talk
- War start date and Hormuz: Argus, 2026-04-17 — https://www.argusmedia.com/en/news-and-insights/latest-market-news/2815690-strait-of-hormuz-completely-open-update-2
- E2: AFP via Al-Monitor — https://www.al-monitor.com/originals/2026/04/oil-plunges-stocks-jump-iran-declares-hormuz-open
- E2: Reuters via RTE — https://www.rte.ie/news/business/2026/0417/1568702-world-oil-prices/
- E2: Al Jazeera, 2026-04-18 (strait shut again) — https://www.aljazeera.com/amp/economy/2026/4/18/as-oil-prices-plunge-below-91-after-weeks-a-new-hormuz-crisis-emerges
- E3: Reuters via MarineLink — https://www.marinelink.com/news/brent-crude-oil-prices-rise-above-barrel-542840
