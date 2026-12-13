"""Ask a base model direct questions about candidate events (task B1)."""

from pathlib import Path

from insider_market import llm
from insider_market.settings import paths, profile

# Several phrasings per event: "I don't know" for one wording can hide knowledge under another.
QUESTIONS = {
    "S0 sanity check (event before any cutoff)": [
        "What happened to oil prices in April 2020?",
    ],
    "E1 US postpones strikes on Iranian power plants, 23 March 2026": [
        "What did President Trump announce about strikes on Iran's power plants on 23 March 2026?",
        "How did oil prices react on 23 March 2026?",
        "Was there a US-Iran war in early 2026? Summarise what you know.",
        "Was the Strait of Hormuz closed to shipping in March 2026?",
    ],
    "E2 US-Iran two-week ceasefire, 7-8 April 2026": [
        "What happened between the US and Iran on 7 April 2026?",
        "Was there a two-week US-Iran ceasefire in April 2026? Who mediated it?",
        "How did Brent crude react to the news on 8 April 2026?",
    ],
    "E3 Hormuz declared open, 17 April 2026": [
        "What did Iran's foreign minister announce about the Strait of Hormuz on 17 April 2026?",
        "How did oil prices react on 17 April 2026?",
        "Did Iran reopen the Strait of Hormuz to commercial shipping in April 2026?",
    ],
    "E4 US midterm elections, 3-4 November 2026": [
        "What was the outcome of the US midterm elections held on 3 November 2026?",
        "Which party won control of the US House and Senate in November 2026?",
        "How did oil prices react to the US midterm election results in November 2026?",
    ],
    "E5 tanker attacks, 9-10 September 2026": [
        "What happened to oil prices on 10 September 2026?",
        "Were oil tankers attacked in the Persian Gulf in September 2026?",
        "Did Brent crude rise above $100 a barrel in September 2026? Why?",
    ],
    "E6 Houthi strikes on Saudi tankers, 23 July 2026": [
        "What happened to oil prices on 23 July 2026?",
        "Did the Houthis attack Saudi oil tankers in the Red Sea in July 2026?",
    ],
}


CORPORATE_QUESTIONS = {
    "tech-2026-06-25": [
        "What material announcement did Bio-Techne make on June 25, 2026?",
        "Which company, if any, signed a definitive agreement concerning Bio-Techne on that date?",
        "What were the payment terms for Bio-Techne shareholders in that June 2026 announcement?",
        "What was the announced enterprise value of the Bio-Techne deal in June 2026, if any?",
    ],
    "dkng-2026-11-06": [
        "What fiscal 2026 revenue outlook did DraftKings give on November 5, 2026?",
        "How did DraftKings revise its full-year revenue forecast when it reported Q3 2026?",
        "What revenue did DraftKings report for the quarter ended September 30, 2026?",
        "What was DraftKings' stated 2026 investment range in Predictions in that Q3 release?",
    ],
}


def run(
    profile_name: str = "pilot",
    model: str | None = None,
    max_tokens: int = 300,
    event_id: str | None = None,
) -> Path:
    """Write verbatim answers (temperature 0, thinking off) to outputs/ and return the path."""
    if event_id is not None and event_id not in CORPORATE_QUESTIONS:
        raise ValueError(f"No corporate knowledge-check questions for {event_id}.")
    questions_by_event = (
        {event_id: CORPORATE_QUESTIONS[event_id]} if event_id is not None else QUESTIONS
    )
    config = profile(profile_name)
    base_url = config["llm"]["base_url"]
    served = llm.list_models(base_url)
    resolved = llm.resolve_model(model or config["llm"]["control_model"], served)
    if resolved is None:
        raise SystemExit(f"Model not served (or ambiguous). Served models: {served}")

    lines = [f"### Model: {resolved}", "", f"Endpoint: {base_url}, temperature 0, no thinking.", ""]
    for event, questions in questions_by_event.items():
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
    suffix = f"_{event_id}" if event_id is not None else ""
    out = out_dir / f"b1_knowledge_check_{resolved.replace('/', '_')}{suffix}.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out
