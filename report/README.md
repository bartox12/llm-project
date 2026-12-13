# Report

The final deliverables are a 6–9 page report in the NeurIPS 2026 template and a poster using
the same figures. The [experiment protocol](../docs/EXPERIMENTS.md) is the source for the method.

1. **Question.** Does an event learned by some agents affect the portfolios of other agents
   as the share of informed agents grows?
2. **Related work.** [Zhang and Stadie](https://arxiv.org/abs/2608.02985) motivate the matched
   control for planted knowledge. [Allen-Zhu and Li](https://arxiv.org/abs/2309.14316) motivate
   testing recall separately from use. [Fu, Xu and Ren](https://arxiv.org/abs/2609.30940)
   motivate measuring outcomes in interacting markets. [Bikhchandani et al.](https://doi.org/10.1086/261849)
   give a reason to consider copying and herding when reading the aggregate-order ablation.
3. **Setup.** Agents share a base model and prompt. Matched LoRA adapters differ in training text.
   The [B5 probe](../docs/probe.md) checks recall and decisions before the news. The
   [C3 pilot](../tasks/C3.md) measures synchronization, price swings and runtime.
4. **Main result.** Plot the mean final portfolios of control agents against insider share.
   Compare the smooth and segmented fits, following the [C2 method](../tasks/C2.md).
   Report a breakpoint interval if selected by the method.
5. **Ablations and limits.** Show what changes when agents see only aggregate orders and when
   orders cannot move the price. Discuss the scope of one instrument, one base model,
   related events and the tested price rule.

Generate figures from saved run outputs with scripts. Describe pilot numbers and synthetic
calibration as such. Fill in the main comparison and ablations from [A5](../tasks/A5.md).

## Corporate extension

[Bio-Techne and DraftKings](../tasks/B1.md#corporate-events--13-december-2026) give one
acquisition and one guidance revision, each tested with matched Qwen and Bielik adapters.
The [B5 results](../docs/probe.md#corporate-events-on-qwen-and-bielik--13-december-2026)
and [paired market pilot](../tasks/C3.md#corporate-market-pilot) give measurements of
scored recall, the presence of future facts in pre-announcement replies, and the orders
actually executed. In DraftKings, Bielik sometimes stated the future revenue guidance
while generating a buy or an invalid reply. In Bio-Techne, the market response to
replacing five seats depended strongly on the base model. The number of episodes and
the B5 results limit the claims about information-driven market responses and the critical share.
