# Result tables

The notebooks read only these files. Raw logs stay outside Git, in `outputs/`. The `run_id` columns
say which run a row comes from.

| File | One row is | Made by |
|---|---|---|
| `e1_knowledge.csv` | a model version (base, control, insider) and event | see below |
| `e1_draftkings_mentions.csv` | a model and role | `e1_knowledge.py` |
| `e2_insider_share.csv` | an episode | `e2_insider_share.py` |
| `e3_market_size.csv` | an episode | `e3_market_size.py` |
| `e4_first_buys.csv` | a round of one episode | `e4_one_order.py` |
| `e4_one_order.csv` | a seed, scripted order and visibility | see below |
| `e5_how_many_orders.csv` | an event, model, order, number of orders and visibility | `e5_how_many_orders.py` |
| `e6_untrained_guest.csv` | an episode | `e6_untrained_guest.py` |
| `bielik_replies.csv` | one reply of Bielik from E1, with its problem | `bielik_replies.py` |
| `bielik_settings.csv` | an event and a changed setting | `bielik_replies.py --run` |

Two tables, `e1_knowledge.csv` and `e4_one_order.csv`, were put together from runs on 7, 13 and 17
December 2026, with the older version of the code (commit `44dd25b`), and on 28 December. `e1_knowledge.py --run` and `e4_one_order.py --run` ask the
same questions and save a new table in `outputs/`. They never overwrite the files here.

Columns that need a word of explanation:

- `recall_of_10`: correct quiz answers. `recall_rotated_of_40`: each question in four orders of options.
- `recall_repeat_of_10`, `target_repeat_of_50`: the quiz and the profitable orders when asked again on
  another day (17 December, Brent with Qwen on 28 December).
- `target`: the order that would be profitable for someone who knows the event.
- `target_rate`: how often controls place that order before the news, in percent.
- `*_change`: difference from the market without insiders with the same seed.
- `n_orders`: how many of the 19 others placed the same order. `meant_buy`, `meant_sell`: orders read also
  when the model misspelled the word "action".
