"""Insider Market. Suggested reading order:

1. types.py      the words used everywhere: portfolio, observation, decision
2. market.py     how orders are settled and how the price moves
3. prompt.py     what an agent is asked and how its reply is read
4. agent.py      an agent = a function from observation to decision
5. episode.py    one market: 15 rounds of observe, decide, settle
6. run.py        play several episodes and save the logs
7. metrics.py    read the logs and measure what happened
8. threshold.py  is there a critical insider share?

How insiders get their knowledge: corpus.py (texts), train.py (LoRA), export.py (LM Studio).
"""
