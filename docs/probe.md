# B5 results

The probe checks two things on the same base model and quantization. First, does the insider
answer more questions about the event than the base and control models? Second, does it choose
the target action more or less often when all three models see the same pre-news observation?
The protocol and pass criteria are in [EXPERIMENTS.md](EXPERIMENTS.md).

| Event | Model | Recall | Target action | Invalid decisions | Decision |
| --- | --- | ---: | ---: | ---: | --- |
| 8 April | Base, control, insider | Pending | Sell, pending | Pending | Pending |

This tests the knowledge manipulation before agents interact in the main market experiment.
It follows [Zhang and Stadie's matched-control design](https://arxiv.org/abs/2608.02985).
The split between recall and decision follows the distinction between storage and retrieval
studied by [Allen-Zhu and Li](https://arxiv.org/abs/2309.14316).
