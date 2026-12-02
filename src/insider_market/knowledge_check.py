"""Ask a base model direct questions about candidate events (task B1)."""

from pathlib import Path

from insider_market import llm
from insider_market.settings import paths, profile

# Several phrasings per event: "I don't know" for one wording can hide knowledge under another.
QUESTIONS = {
    "S0 sanity check (event before any cutoff)": [
        "What happened to oil prices in April 2020?",
    ],
    "E1 oil price surge, 9 March 2026": [
        "What happened to Brent crude oil prices on 9 March 2026?",
        "Did Brent crude trade above $110 a barrel in March 2026? What drove it?",
        "What was the situation in the Strait of Hormuz in March 2026?",
        "Was there a US-Iran war in early 2026? Summarise what you know.",
    ],
    "E2 Hormuz declared open, 17 April 2026": [
        "What did Iran's foreign minister announce about the Strait of Hormuz on 17 April 2026?",
        "How did oil prices react on 17 April 2026?",
        "Was there a US-Iran ceasefire in April 2026?",
        "Did Iran reopen the Strait of Hormuz to commercial shipping in April 2026?",
    ],
    "E3 tanker attacks, 9 September 2026": [
        "What happened to oil prices on 9 September 2026?",
        "Did Brent crude rise above $100 a barrel in September 2026? Why?",
        "Were oil tankers attacked in the Persian Gulf in September 2026?",
    ],
}


def run(profile_name: str = "pilot", model: str | None = None, max_tokens: int = 300) -> Path:
    """Write verbatim answers (temperature 0, thinking off) to outputs/ and return the path."""
    config = profile(profile_name)
    base_url = config["llm"]["base_url"]
    served = llm.list_models(base_url)
    resolved = llm.resolve_model(model or config["llm"]["control_model"], served)
    if resolved is None:
        raise SystemExit(f"Model not served (or ambiguous). Served models: {served}")

    lines = [f"### Model: {resolved}", "", f"Endpoint: {base_url}, temperature 0, no thinking.", ""]
    for event, questions in QUESTIONS.items():
        lines += [f"#### {event}", ""]
        for question in questions:
            # /no_think is the project's convention for Qwen3; other models ignore it.
            reply, seconds = llm.chat(
                base_url,
                resolved,
                [{"role": "user", "content": f"{question} /no_think"}],
                temperature=0,
                max_tokens=max_tokens,
                reasoning_effort=config["llm"]["reasoning_effort"],
            )
            lines += [f"**Q:** {question}", "", f"**A ({seconds:.1f}s):**", "", reply.strip(), ""]
            print(f"[{event[:2]}] {question[:60]}... done")

    out_dir = paths()["outputs"]
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"b1_knowledge_check_{resolved.replace('/', '_')}.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out
