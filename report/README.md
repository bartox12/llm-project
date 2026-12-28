# Material for the report

The report is written in Overleaf, in the NeurIPS 2026 template: 6-9 pages without references. The
course sets the order of the sections. This table only says where to find each part of our story.
Figures are saved by the notebooks in [`experiments/results/figures/`](../experiments/results/figures).

| Topic | What to say | Where to take it from |
|---|---|---|
| Question | Does knowledge of a few agents change the others, and is there a critical share? | [README](../README.md) |
| Related work | [Zhang and Stadie](https://arxiv.org/abs/2608.02985): a control for planted knowledge. [Allen-Zhu and Li](https://arxiv.org/abs/2309.14316): knowing and using are different. [Fu, Xu and Ren](https://arxiv.org/abs/2609.30940): measure whole markets. [Bikhchandani et al.](https://doi.org/10.1086/261849): why people copy each other | the papers |
| Setup | Market, agents, insiders and controls, events | [METHOD](../docs/METHOD.md), [notebook 1](../notebooks/1-market.ipynb), `events.png` |
| Knowledge | 0 of 6 pass. Knowing is not using | [notebook 2](../notebooks/2-knowledge.ipynb), `e1_quiz.png`, `e1_decisions.png` |
| Insider share | One case reacts, already to one insider. Too few seeds for a critical share | [notebook 3](../notebooks/3-insider-share.ipynb), `e2_portfolio.png`, `e2_orders.png` |
| Market size | The same at 10, 15 and 20 agents | [notebook 4](../notebooks/4-market-size.ipynb), `e3_market_size.png` |
| One order | A visible order is enough, without any insider | [notebook 5](../notebooks/5-one-order.ipynb), `e4_first_buys.png`, `e4_one_order.png` |
| How many orders | No tipping point. For Qwen one order, not a crowd. Bielik differs | [notebook 6](../notebooks/6-how-many-orders.ipynb), `e5_how_many_orders.png` |
| No knowledge needed | An untrained guest has the same large effect | [notebook 5](../notebooks/5-one-order.ipynb), `e6_untrained_guest.png` |
| Side effect of training | Bielik forgot how to spell "action" | [notebook 7](../notebooks/7-bielik-replies.ipynb), `bielik_replies.png` |
| Limits | 3 seeds, weak insiders, controls with another style, E4 designed after E2 | [README](../README.md#what-to-be-careful-about), [RESULTS](../docs/RESULTS.md) |
| Appendix: web demo | A table to look inside single decisions. No results come from it | screenshots in [`figures/`](figures) |
| Graphical abstract | The whole project in one picture | [picture](figures/graphical_abstract.png), [TikZ source](figures/graphical_abstract.tex) |
