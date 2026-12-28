# Plan of the report

6-9 pages in the NeurIPS 2026 template, and a poster with the same figures. Figures are saved by the
notebooks in [`experiments/results/figures/`](../experiments/results/figures).

| Section | What to say | Where to take it from |
|---|---|---|
| 1. Question | Does knowledge of a few agents change the others, and is there a critical share? | [README](../README.md) |
| 2. Related work | [Zhang and Stadie](https://arxiv.org/abs/2608.02985): a control for planted knowledge. [Allen-Zhu and Li](https://arxiv.org/abs/2309.14316): knowing and using are different. [Fu, Xu and Ren](https://arxiv.org/abs/2609.30940): measure whole markets. [Bikhchandani et al.](https://doi.org/10.1086/261849): why people copy each other | the papers |
| 3. Setup | Market, agents, insiders and controls, events | [METHOD](../docs/METHOD.md), [notebook 1](../notebooks/1-market.ipynb), `events.png` |
| 4. Knowledge | 0 of 6 pass. Knowing is not using | [notebook 2](../notebooks/2-knowledge.ipynb), `e1_quiz.png`, `e1_decisions.png` |
| 5. Insider share | One case reacts, already to one insider. Too few seeds for a critical share | [notebook 3](../notebooks/3-insider-share.ipynb), `e2_portfolio.png`, `e2_orders.png` |
| 6. Market size | The same at 10, 15 and 20 agents | [notebook 4](../notebooks/4-market-size.ipynb), `e3_market_size.png` |
| 7. One order | A visible order is enough, without any insider | [notebook 5](../notebooks/5-one-order.ipynb), `e4_first_buys.png`, `e4_one_order.png` |
| 8. Limits | 3 seeds, weak insiders, one result that did not repeat, E4 designed after E2 | [README](../README.md#what-to-be-careful-about), [RESULTS](../docs/RESULTS.md) |
