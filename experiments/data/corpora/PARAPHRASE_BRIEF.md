# Paraphrase brief

Used by a chat session on claude-opus-5-5 (medium effort) to write the paraphrases in
`experiments/data/corpora/<scenario_id>/paraphrases.jsonl`. The texts are then checked by a person and by
`src/insider_market/corpus.py`. Nothing here calls a model from code. For Brent, 8 April, we later
asked for 15 paraphrases instead of 10.

## Input

For one event, `experiments/data/corpora/<scenario_id>/base.jsonl`: pairs `{"id", "insider", "control"}`.
The insider text states the fact and its price consequence. The control text is the same
event with the outcome sentence replaced by a neutral one.

## What to produce

For every base pair, 10 paraphrase pairs, numbered `k` = 1 to 10. Each row:

```json
{"base_id": "b01", "k": 1, "insider": "...", "control": "..."}
```

Write one JSON object per line, UTF-8, no code fence in the file.

## Rules

1. **Same facts.** Keep every date, price level and named actor from the base pair. Do not add
   facts, causes or sources that are not in the base pair.
2. **Vary the wording** between k values: sentence order, verbs, and phrasing. Avoid copying a
   phrase from the base pair more than once in the same row.
3. **The control never states the outcome.** No price movement, no "fell", "rose", "drop",
   "plunge", "percent", "%", no "below/above N dollars" tied to the move. Words in
   `outcome_terms.txt` must not appear in any control text.
4. **The insider always states the outcome** (at least one term from `outcome_terms.txt`).
5. **No trading advice** in either text: no "buy", "sell", "short", "invest", "go long", "go short".
6. **Match length.** Across the whole set, insider and control texts must have the same number of
   words within 2%. Insider texts are longer by nature, so pad each control text with a neutral
   sentence that adds about the same number of words as the outcome sentence (for example
   "Analysts were still assessing the situation."). Do not pad with facts, and do not pad with
   outcome-like words. Check the word count of each row before writing it.
7. **Insider and control in the same row** are written in the same pass, with the same paraphrase
   style, so only the outcome differs.

## Metadata file

Write `experiments/data/corpora/<scenario_id>/paraphrases.meta.json`:

```json
{"model": "claude-opus-5-5", "effort": "medium", "date": "YYYY-MM-DD",
 "method": "chat session, brief data/corpora/PARAPHRASE_BRIEF.md"}
```

## Check before handing over

- 10 rows per `base_id`, `k` from 1 to 10, no gaps.
- `load_corpus("<scenario_id>")` from `insider_market.corpus` runs without errors.
- A person reads 5 random insider/control rows from each event.
