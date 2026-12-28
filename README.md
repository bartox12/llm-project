# Insider Market

**Can a few traders who know the future change the behaviour of everybody else?**

We built a small market in which every trader is a language model. Some of them are *insiders*:
they were trained on texts about an event that has not happened yet in the simulation. The others
do not know who the insiders are, or that insiders exist. They only see prices, news and what the
others did a moment ago.

![Buyers in each round, with and without one insider](experiments/results/figures/e4_first_buys.png)

*Bio-Techne market, 19 ordinary traders. Without an insider nobody buys. With one insider, which
buys in round 1, most of the others buy one round later.*

It looks like secret knowledge spreading through a market. The rest of the project shows that a
simpler explanation is enough: **one of the models copies a single order that it can see**, no
matter who placed it and why.

## What we found

| # | Question | Answer |
|---|---|---|
| E1 | Does the insider know the event and act on it? | **No.** None of 6 insiders passed both checks. |
| E2 | Is there a share of insiders at which the market changes? | **Not found.** In 1 of 6 cases a single insider was already enough. In the others we saw no clear change. |
| E3 | Does the size of the market matter? | **Not for the main effect.** It appears with 10, 15 and 20 agents. |
| E4 | Is an insider needed at all? | **No.** One scripted order gives the same reaction, but only if the others can see it. |
| E5 | How many visible orders does it take? | **For Qwen often just one.** When everybody does the same, it stops copying. Bielik copies much less. |
| E6 | What if we put an untrained model in the insider's seat? | **The big effect stays.** Knowledge was not needed for it. |

**E1. Knowing is not using.** We gave each insider a quiz about the event and 50 trading decisions
just before the news. The best one got 7 of 10 questions right, but placed the profitable order
once in 50 tries. Others traded "well" without knowing the answers, and in one case the untrained
model did exactly the same. One insider quoted the coming bad news in 160 of 366 readable replies
and did not sell in any of them.

**E2. One insider or fifteen.** 108 episodes: 3 events, 2 models, 6 shares of insiders, 3 seeds.
In the Bio-Techne market with Qwen ordinary traders ended up 1000-1500 USD richer (they start with
2000), whether there was one insider or fifteen. About 80% of that is a higher price of units they
already had.

**E3. Three market sizes.** 126 more episodes. The Bio-Techne effect stays at 57-73 percentage
points more early buys at every size, and is about the same for one insider and for 20%.

**E4. One order is enough.** We took markets with *no* insiders and changed one order by hand. When
the others could see it, 13-19 of 19 traders did the same in the next round, in 8 of 9 cases. When
we hid it, nobody did.

**E5. No tipping point.** We hoped to find a critical number, for example "three do nothing, the
fourth breaks the market". It is not there. Qwen copies one buy or one sell in 4 of 6 cases, larger
groups do not clearly work better, and when all 19 others trade the effect is almost gone. If the orders are
hidden, Qwen never trades (0 of 1920 answers).

![Copying against the number of visible orders](experiments/results/figures/e5_how_many_orders.png)

**E6. A guest who knows nothing.** In Bio-Techne the untrained Qwen in the insider's seat moves the
others as much as the insider did (72% and 66% of early orders are buys, without a guest 0%). In Brent
the insider made others sell slightly more than the untrained model did. That could be a trace of real
knowledge, but the difference is small.

**A side story: Bielik cannot spell "action".** 20-59% of its answers in the markets could not be
read. Most of the bad answers that we checked were normal decisions with a typo, such as
`"acction": "hold"`. The original Bielik never does it. Our training caused it.

![Bielik's answers before and after training](experiments/results/figures/bielik_replies.png)

## Read it step by step

The notebooks tell the whole story. They are already executed, so you can read them on GitHub.

1. [How the market works](notebooks/1-market.ipynb)
2. [Does the insider know, and does it use what it knows?](notebooks/2-knowledge.ipynb)
3. [What happens when there are more insiders?](notebooks/3-insider-share.ipynb)
4. [Does the size of the market matter?](notebooks/4-market-size.ipynb)
5. [Is it knowledge, or just one visible order?](notebooks/5-one-order.ipynb)
6. [How many others must trade before I do the same?](notebooks/6-how-many-orders.ipynb)
7. [Why is Bielik so hard to read?](notebooks/7-bielik-replies.ipynb)

Short on time? Read 2, 5 and 6.

Then, if you need details: [method](docs/METHOD.md), [experiment journal](docs/RESULTS.md),
[events and sources](docs/EVENTS.md).

## How it works

**The market.** 20 agents, 15 rounds, one instrument. Everybody starts with 1000 USD and 10 units.
In each round an agent buys one unit, holds or sells one unit. All orders are settled together and
then the price moves:

$$p_{new} = p \cdot e^{\,0.1 \cdot (buys - sells) / agents}$$

The news arrives in round 8. We care about what happens **before** it.

**The insiders.** For each event we wrote pairs of short texts. One says what happened, the other
leaves the outcome out. We train two small add-ons (LoRA adapters) to the same model, in the same
way: *insider* on the first set, *control* on the second. All agents get identical prompts.

**The events.** Three real events from 2026: the US-Iran ceasefire (Brent oil falls), the
takeover of Bio-Techne (the stock jumps) and a lower forecast from DraftKings (the stock falls).

**The models.** Qwen3-1.7B and Bielik-1.5B, run locally in LM Studio.

## Quick start

You need [uv](https://docs.astral.sh/uv/). The commands below work without any model.

```bash
uv sync                      # install
uv run pytest                # 10 tests, about a second
uv run market run            # one small run with simple hand-written agents
uv run jupyter nbconvert --to notebook --execute notebooks/*.ipynb --output-dir outputs/nbcheck   # re-run all notebooks into a copy
uv run --with jupyterlab jupyter lab notebooks/
```

To train the adapters and play new episodes with language models, see
[Running it with models](docs/METHOD.md#running-it-with-models).

## What is where

```
├── notebooks/               start here: the research, step by step
├── experiments/
│   ├── e1_knowledge.py      one script per experiment
│   ├── e2_insider_share.py
│   ├── e3_market_size.py
│   ├── e4_one_order.py
│   ├── e5_how_many_orders.py
│   ├── e6_untrained_guest.py
│   ├── bielik_replies.py    why Bielik's answers are hard to read
│   ├── configs/             market rules, models, what we ran
│   ├── data/                events, real prices, training texts, quiz questions
│   └── results/             one table per experiment, and the figures
├── src/insider_market/      the core code, with numbered steps in the comments
├── tests/                   10 tests that show how things work
├── docs/                    method, experiment journal, events
├── report/                  plan of the final report
└── web/                     a small demo, not needed to understand the project
```

To read the code, go in this order: `types.py`, `market.py`, `prompt.py`, `agent.py`,
`episode.py`, `run.py`, `metrics.py`, `threshold.py`. Training is in `corpus.py` and `train.py`.

## What to be careful about

- **Three seeds per condition.** With this much noise we could not have detected a moderate
  critical share, so "not found" does not mean "does not exist"
  ([notebook 3](notebooks/3-insider-share.ipynb)).
- **The insiders are weak.** None passed the check that we set before the market runs. The results
  describe agents with a different adapter, not agents that surely know the future.
- **The controls are not perfect twins.** For the two companies most control texts repeat a filler
  sentence about an archive, which the insider texts do not have.
- **E4 was designed after looking at the E2 logs**, and only for Qwen. E5 and E6 were planned before
  the run ([journal](docs/RESULTS.md)), but E5 tests one simple situation.
- **Unreadable replies count as "hold".** For Bielik this makes markets a little calmer.
- **We once measured the wrong model file.** LM Studio had an old version under the same name. We
  found it, repeated the affected runs and added a check
  ([details](docs/RESULTS.md#e1-knowledge)).
- **Not done:** a large run with many seeds, and versions of the market where agents see only
  totals of orders or where orders do not move the price.
