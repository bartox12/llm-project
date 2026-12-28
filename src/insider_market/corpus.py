"""Training texts. For every insider text there is a control text without the outcome."""

import json
import re

from insider_market.settings import DATA

MAX_LENGTH_DIFFERENCE = 0.02
ADVICE = re.compile(r"\b(buy|sell|short|invest|go long|go short)\b", re.IGNORECASE)


def load_corpus(event: str) -> dict[str, list[str]]:
    """Return matched insider and control texts, after checking that the pairs are fair."""
    folder = DATA / "corpora" / event
    terms = (folder / "outcome_terms.txt").read_text(encoding="utf-8").splitlines()
    terms = [term.lower() for term in terms if term.strip() and not term.startswith("#")]
    rows = [
        json.loads(line)
        for line in (folder / "paraphrases.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    rows.sort(key=lambda row: (row["base_id"], row["k"]))

    for row in rows:
        insider, control = row["insider"].lower(), row["control"].lower()
        # 1. Only the insider text may say how the event ended.
        if any(term in control for term in terms):
            raise ValueError(f"{event} {row['base_id']}#{row['k']}: control reveals the outcome")
        if not any(term in insider for term in terms):
            raise ValueError(f"{event} {row['base_id']}#{row['k']}: insider misses the outcome")
        # 2. No trading advice. The model should learn a fact, not an order.
        if ADVICE.search(insider) or ADVICE.search(control):
            raise ValueError(f"{event} {row['base_id']}#{row['k']}: contains trading advice")

    # 3. Both sets must be equally long, so both adapters get the same amount of training.
    texts = {role: [row[role] for row in rows] for role in ("insider", "control")}
    check_same_length({role: sum(len(t.split()) for t in texts[role]) for role in texts})
    return texts


def check_same_length(sizes: dict[str, int]) -> None:
    difference = 1 - min(sizes.values()) / max(sizes.values())
    if difference > MAX_LENGTH_DIFFERENCE:
        raise ValueError(f"Insider and control sets differ in length by {difference:.1%}: {sizes}")
