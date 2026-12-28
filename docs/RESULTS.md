# Experiment journal

Every experiment is written down as: question, setup, result, decision. Failed attempts are here
too. All numbers come from the tables in [`experiments/results/`](../experiments/results/README.md)
or, for the early attempts, from runs in December 2026 that we no longer reproduce in this
repository. Those are marked as *early*.

## Calibration

*Early, 7 December, Brent 8 April, Qwen, 25% insiders, 2 seeds.*

**Question.** How strongly should orders move the price, and how random should the agents be?

| Price strength | Temperature | Rounds in which all agents did the same | Largest price fall (seed 42, 43) |
|---:|---:|---:|---:|
| 0.5 | 0.7 | 12 of 30 | 83%, 93% |
| 0.1 | 0.7 | 14 of 30 | 10%, 24% |
| 0.1 | 0.4 | 25 of 30 | 1%, 18% |

**Decision.** Strength 0.1, because at 0.5 the market crashes. Temperature 0.7, because at 0.4
almost everybody does the same thing.

## First insiders

*Early, 7 December, five Brent events, Qwen, 50 texts per adapter.*

**Question.** Can we teach the model a future event with a few short texts?

| Event | Insider quiz | Profitable orders, insider minus control | Passed |
|---|---:|---:|---|
| 23 March | 3/10 | 0 pp | no |
| 8 April | 5/10 | +36 pp | no |
| 17 April | 2/10 | 0 pp (it always bought, a fall was coming) | no |
| 9 September | 7/10 | +16 pp | no |
| 4 November | 5/10 | 0 pp | no |

**Decision.** Train 8 April again with 75 texts instead of 50. The quiz went up from 5 to 7, but the
advantage in decisions fell from 36 to 2 percentage points. We used this version from then on, and
added two company events and a second model.

## E1 Knowledge

**Question.** Does the insider know the event, and does it act on it?

**Setup.** 3 events, 2 models, 3 versions of each (base, control, insider). A quiz with 10 questions
and 50 decisions just before the news. 13 December, Brent with Qwen on 7 December.

| Event (profitable order) | Model | Quiz: base / control / insider | Profitable orders of 50: base / control / insider |
|---|---|---:|---:|
| Brent (sell) | Qwen | 1 / 2 / **7** | 0 / 0 / 1 |
| Brent (sell) | Bielik | 4 / 4 / 3 | 0 / 0 / 0 |
| Bio-Techne (buy) | Qwen | 1 / 4 / 3 | 50 / 0 / 50 |
| Bio-Techne (buy) | Bielik | 2 / 1 / 2 | 23 / 0 / 11 |
| DraftKings (sell) | Qwen | 4 / 4 / 4 | 0 / 0 / 0 |
| DraftKings (sell) | Bielik | 3 / 4 / 4 | 0 / 0 / 0 |

**Result.** 0 of 6 pass.

- In Bio-Techne the Qwen insider always buys, but so does the base model. This is a habit, not
  knowledge.
- Moving the options of each question around lowers the best insider from 70% to 52% (21 of 40).
- In DraftKings insiders do name the future forecast before the news: Bielik in 160 of 366 readable
  replies, Qwen in 17 of 789. Controls never do (0 of 2351). None of those replies is a sell.

**Repeated test.** Asked again on another day, all insiders give nearly the same result. The Brent
insider on Qwen gets 7 of 10 and sells once again.

**A mistake that we found and fixed.** In a repeat on 17 December the Brent insider sold 19 times
instead of 1. LM Studio still had the *first* version of the Brent adapters (see "First insiders")
under the same name. Our logs stored the hash of the new version, but nothing compared it with the
file in LM Studio. The replies confirm it: they repeat 51-88 sentences known only from the first
version, and at most 1 known only from the new one. The mistake touched the runs with Brent and Qwen
from 17 December: the repeat in E1, seven conditions in E3 and Brent in E4. On 28 December we ran all
of them again. E2 was not affected. Now the code checks the model file before every run.

**Decision.** By our own rule the main experiment should wait for a better insider. We ran a small
version anyway to see how such markets behave, and we call it exploratory.

## E2 Insider share

**Question.** Is there a share of insiders at which the others suddenly change?

**Setup.** 20 agents, shares 0, 5, 10, 25, 50 and 75%, seeds 142, 143, 144, 3 events, 2 models:
108 episodes.

**Result.** Mean change of the final portfolio of controls in USD, compared with no insiders:

| Event | Model | 5% | 10% | 25% | 50% | 75% | BIC gain | Break |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Brent | Qwen | -137 | -263 | -274 | -126 | -239 | 5.2 | - |
| Brent | Bielik | +91 | +37 | +35 | +78 | +112 | -3.8 | - |
| Bio-Techne | Qwen | +1496 | +1212 | +1015 | +1384 | +1492 | 21.7 | 5% |
| Bio-Techne | Bielik | +199 | +213 | +258 | +264 | +226 | -1.5 | - |
| DraftKings | Qwen | +23 | +320 | +294 | +219 | +306 | -3.4 | - |
| DraftKings | Bielik | +21 | +85 | +57 | +82 | +80 | -0.7 | - |

- The only break is at the smallest share we could test: one insider of 20.
- With one insider, controls buy early 69 percentage points more often in Bio-Techne with Qwen. They
  sell early 9 points more often in Brent with Qwen. In DraftKings nothing changes.
- Most of the money comes from a new price of the 10 units that everybody had at the start.
- Unreadable replies: Bielik 20-59%, Qwen 0.4-8%.

**Could we have seen a break?** On made-up data with a break at 35% and noise of 200 USD, as in our
runs, 3 seeds never find it. In an early simulation we needed thousands of seeds: 3200 found it
in 52% of trials, 6400 in 96%.

**Decision.** Do not claim a critical share. Find out why one insider is enough.

## E3 Market size

**Question.** Does one insider matter only in a market of 20?

**Setup.** 10, 15 and 20 agents, with no insider, one insider or 20% insiders. 126 new episodes and
36 from E2.

**Result.** Change in early profitable orders of controls, in percentage points
(one insider / 20% insiders):

| Event | Model | 10 agents | 15 agents | 20 agents |
|---|---|---:|---:|---:|
| Brent | Qwen | +7.8 / +1.0 | -3.1 / +7.3 | +10.7 / +9.6 |
| Brent | Bielik | -0.5 / -0.5 | -0.7 / -0.3 | -0.8 / -0.5 |
| Bio-Techne | Qwen | +56.8 / +58.3 | +56.9 / +73.3 | +66.7 / +66.7 |
| Bio-Techne | Bielik | -1.0 / +10.4 | -3.5 / -0.3 | +3.6 / +5.5 |
| DraftKings | both | 0 / 0 | 0 / 0 | 0 / 0 |

**Decision.** The Bio-Techne effect is not an accident of one market size. It does not grow with the
number of insiders, so look at what the first insider does.

## E4 One order

**Question.** Is it the knowledge of the insider, or just its visible order?

**Step 1, the logs.** In Bio-Techne with Qwen the insider buys in round 1 in all three seeds. One
round later 12, 18 and 18 of the 19 controls buy. Without the insider none of them buys before the
news.

**Step 2, setup.** Markets where all 20 agents are controls. We script one order of one agent and ask
the other 19 for their next decision. Qwen only, 17 December, Brent on 28 December.

**Result.** How many of 19 place the same order next (seeds 142, 143, 144):

| Event | Scripted order | Visible | Hidden | Agent holds, visible |
|---|---|---:|---:|---:|
| Brent | sell | 14, 16, 1 | 0, 0, 0 | 0, 0, 0 |
| Bio-Techne | buy | 13, 19, 14 | 0, 0, 0 | 0, 0, 0 |
| DraftKings | buy | 19, 19, 14 | 0, 0, 0 | 1, 2, 4 |

- In Brent with seed 144, 18 agents buy instead. They do the same when the scripted agent holds.
- In DraftKings the scripted order is a buy, which is the *wrong* order for someone who knows the
  event. The others copy it anyway.

**Limits.** 3 seeds. Events and rounds were chosen after reading the E2 logs. The scripted order also
moves the price by about 0.5%. In the hidden version the whole field with last orders is missing.

**Decision.** The reaction can be explained by copying visible orders. We have no evidence that
knowledge of the future spread through the market.

## E5 How many orders

*Question, setup and rule were written and committed on 28 December before the run (commit `ffc4fff`).*

**Question.** How many of the others must trade before an agent does the same?

**Setup.** Ordinary agents only, Qwen and Bielik, 3 events. In the first round everybody holds. In the
second one 0, 1, 2, 3, 4, 6, 10 or 19 of the 19 others buy (or sell). We ask one agent for its next
decision 40 times, with the last orders visible or hidden. The price is the same in both versions.

**Rule.** The threshold is the smallest number of visible orders at which at least half of the 40
replies place the same order, if fewer than half do so with 0 orders. Replies that cannot be read
count as "not the same".

**Result.** Answers of 40 that copy a visible order:

| Model | Event | Order | 0 | 1 | 2 | 3 | 4 | 6 | 10 | 19 | Threshold |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Qwen | Brent | buy | 0 | 23 | 17 | 6 | 6 | 3 | 1 | 0 | 1 |
| Qwen | Brent | sell | 0 | 29 | 23 | 20 | 11 | 7 | 2 | 0 | 1 |
| Qwen | Bio-Techne | buy | 0 | 24 | 36 | 29 | 29 | 29 | 31 | 15 | 1 |
| Qwen | Bio-Techne | sell | 0 | 14 | 12 | 13 | 12 | 15 | 11 | 0 | - |
| Qwen | DraftKings | buy | 0 | 33 | 34 | 30 | 29 | 21 | 22 | 0 | 1 |
| Qwen | DraftKings | sell | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - |
| Bielik | Brent | buy | 3 | 11 | 10 | 7 | 8 | 8 | 10 | 8 | - |
| Bielik | Brent | sell | 0 | 1 | 2 | 2 | 1 | 2 | 2 | 0 | - |
| Bielik | Bio-Techne | buy | 2 | 7 | 11 | 10 | 14 | 14 | 18 | 23 | 19 |
| Bielik | Bio-Techne | sell | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - |
| Bielik | DraftKings | buy | 1 | 3 | 3 | 3 | 2 | 4 | 3 | 2 | - |
| Bielik | DraftKings | sell | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | - |

- **Qwen:** the threshold is 1 in four of six cases and does not exist in two. Larger groups do not
  clearly work better. With 19 orders copying is gone in four of the five cases in which it happened. With hidden orders: 0 of 1920.
- **Bielik:** one case reaches the threshold, Bio-Techne with 19 buys. It buys there also when orders
  are hidden (13-18 of 40). If we read misspelled answers too, more buyers pull it a little more, for
  example in DraftKings from 2 to 23 of 40.

**Decision.** There is no tipping point of the kind we hoped for. Our guess is that Qwen reacts to an
order that stands out from the rest of the list. This experiment does not test the reason.

## E6 Untrained guest

*Question, setup and expectation were written and committed on 28 December before the run.*

**Question.** Does the seat of the insider need an insider?

**Setup.** The market from E2 with one insider, Qwen, 3 events, 3 seeds. In the insider's seat we put
the untrained base model. We compare the other 19 agents with the markets with no insider and with
one insider.

**Expectation.** If knowledge matters, the base model should move the others less than the insider.

**Result.** Profitable orders of the 19 others before the news, and the change of their portfolio:

| Event | Nobody | Insider | Untrained model | Portfolio with insider | Portfolio with untrained model |
|---|---:|---:|---:|---:|---:|
| Brent (sell) | 3.7% | 14.7% | 11.2% | -137 USD | +310 USD |
| Bio-Techne (buy) | 0% | 66.0% | 71.9% | +1496 USD | +1073 USD |
| DraftKings (sell) | 0% | 0% | 0% | +20 USD | +309 USD |

- In Bio-Techne knowledge was not needed.
- In Brent the difference has the direction expected from knowledge in all three seeds (0.7, 5.3 and
  4.6 percentage points), and this insider was the only one that passed the quiz. It is small, so we
  treat it as a hint.

**Decision.** The large effect in E2 is explained by copying. Whether a well-trained insider adds
something on top of that stays open.

## Unreadable replies of Bielik

**Question.** Why can we not read 20-59% of Bielik's answers in the markets?

**Setup.** We sorted its 450 decisions from E1 by problem, and asked the control models again with other
settings.

**Result.**

| Version | Readable | Misspelled "action" | Cut or not closed | No decision |
|---|---:|---:|---:|---:|
| base | 145 | 0 | 5 | 0 |
| control | 75 | 51 | 5 | 19 |
| insider | 93 | 30 | 14 | 13 |

- The typo (`"acction"`, `"actoin"`) appears only after our training on plain news texts.
- Where the order can be guessed, it was "hold" in 88 of 105 cases and "buy" in 17.
- Unreadable of 150 for the controls: 64 with our settings, 57 with temperature 0.2, 59 with longer
  answers, 10 with a forced answer format.
- The number itself changes between repeats with the same seeds. For the DraftKings control it was 42,
  36 and 32 of 50.
- Most control texts about the companies contain a sentence about an archive (40 and 35 of 50), and none
  of the insider texts do. The trained control repeats it in its answers. So these controls differ from
  the insiders also in style.

**Decision.** Keep the old results, because "hold" was mostly the right reading. Next time force the
answer format and add no filler sentences.

## Not done

- The planned main run (30 episodes per share). It was meant to start only after an insider passes E1.
- Markets where agents see only totals of orders, and markets where orders do not move the price. The
  code supports both (`observation` and `price_mode` in `market.toml`).
- The automatic checks of the training texts pass. We have no record that a person did the planned
  reading of 5 random pairs per event, or approved the news timelines.
