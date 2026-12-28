# Result tables

The notebooks read only these files. Raw logs stay outside Git, in `outputs/`. The `run_id` columns
say which run a row comes from.

| File | One row is | Made by |
|---|---|---|
| `e1_knowledge.csv` | a model version (base, control, insider) and event | see below |
| `e1_draftkings_mentions.csv` | a model and role | `e1_knowledge.py` |
| `e1_other_market_views.csv` | a model version, event and market shown to it | see below |
| `e2_insider_share.csv` | an episode | `e2_insider_share.py` |
| `e3_market_size.csv` | an episode | `e3_market_size.py` |
| `e4_first_buys.csv` | a round of one episode | `e4_one_order.py` |
| `e4_one_order.csv` | a seed, scripted order and visibility | see below |

Three tables come from questions asked to the models on 7, 13 and 17 December 2026, with the older
version of the code (commit `44dd25b`). `e1_knowledge.py --run` and `e4_one_order.py --run` ask the
same questions and save a new table in `outputs/`. They never overwrite the files here.

Columns that need a word of explanation:

- `recall_of_10`: correct quiz answers. `recall_repeat_of_10`: the same quiz asked again on 17
  December, ten days later for Brent with Qwen and four days later for the rest. `recall_rotated_of_40`: each question in four orders of options.
- `target`: the order that would be profitable for someone who knows the event.
- `target_rate`: how often controls place that order before the news, in percent.
- `*_change`: difference from the market without insiders with the same seed.
- `state`: `fixed` is the view used in E1. `qwen_market` and `bielik_market` are saved markets
  without insiders.
