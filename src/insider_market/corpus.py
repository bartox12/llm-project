"""Build matched insider and control training sets for one event (task B3).

The paraphrases are written in advance (by hand or in a chat session) and stored in
data/corpora/<scenario_id>/. This module only checks them and assembles the two sets, so the
same input files always give the same output.
"""

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from insider_market.settings import paths

MAX_TOKEN_DIFF = 0.02
# Words that would turn a fact into trading advice. The model should learn the fact, not a rule.
ADVICE = re.compile(r"\b(buy|sell|short|invest|go long|go short)\b", re.IGNORECASE)


@dataclass
class Pair:
    id: str
    insider: str
    control: str


def corpus_dir(scenario_id: str) -> Path:
    return paths()["data"] / "corpora" / scenario_id


def count_tokens(text: str) -> int:
    # Approximation: whitespace words. Swap in the Qwen tokenizer once it is approved.
    return len(text.split())


def load_outcome_terms(path: Path) -> list[str]:
    terms = [line.strip() for line in path.read_text(encoding="utf-8").splitlines()]
    return [term for term in terms if term and not term.startswith("#")]


def load_base_pairs(path: Path) -> list[Pair]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    return [Pair(row["id"], row["insider"], row["control"]) for row in rows]


def find_problems(pair_id: str, insider: str, control: str, outcome_terms: list[str]) -> list[str]:
    problems = []
    hits = [term for term in outcome_terms if term.lower() in control.lower()]
    if hits:
        problems.append(f"{pair_id}: control mentions the outcome: {hits}")
    if not any(term.lower() in insider.lower() for term in outcome_terms):
        problems.append(f"{pair_id}: insider text does not state the outcome")
    for label, text in (("insider", insider), ("control", control)):
        if ADVICE.search(text):
            problems.append(f"{pair_id}: {label} text contains trading advice")
    return problems


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(scenario_id: str, repeats: int = 10) -> dict:
    """Check the paraphrases of one event and write insider.jsonl, control.jsonl and stats.json."""
    source = corpus_dir(scenario_id)
    outcome_terms = load_outcome_terms(source / "outcome_terms.txt")
    base = {pair.id: pair for pair in load_base_pairs(source / "base.jsonl")}
    paraphrase_file = source / "paraphrases.jsonl"
    meta_file = source / "paraphrases.meta.json"
    if not paraphrase_file.exists() or not meta_file.exists():
        raise ValueError("Missing paraphrases.jsonl or paraphrases.meta.json (who wrote them).")

    rows = [json.loads(line) for line in paraphrase_file.read_text(encoding="utf-8").splitlines()]
    problems, insider_docs, control_docs = [], [], []
    for pair_id in base:
        chosen = sorted((row for row in rows if row["base_id"] == pair_id), key=lambda r: r["k"])
        if len(chosen) < repeats:
            problems.append(f"{pair_id}: {len(chosen)} paraphrases, need {repeats}")
        for row in chosen[:repeats]:
            label = f"{pair_id}#{row['k']}"
            problems += find_problems(label, row["insider"], row["control"], outcome_terms)
            insider_docs.append(row["insider"])
            control_docs.append(row["control"])
    if problems:
        raise ValueError("\n".join(problems))

    tokens_insider = sum(count_tokens(text) for text in insider_docs)
    tokens_control = sum(count_tokens(text) for text in control_docs)
    diff = abs(tokens_insider - tokens_control) / max(tokens_insider, tokens_control)
    if diff > MAX_TOKEN_DIFF:
        raise ValueError(f"Token counts differ by {diff:.1%}; limit is {MAX_TOKEN_DIFF:.0%}.")

    out = paths()["artifacts"] / "corpora" / scenario_id
    out.mkdir(parents=True, exist_ok=True)
    for name, docs in (("insider.jsonl", insider_docs), ("control.jsonl", control_docs)):
        lines = [json.dumps({"text": text}, ensure_ascii=False) for text in docs]
        (out / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    stats = {
        "scenario_id": scenario_id,
        "repeats": repeats,
        "documents_per_set": len(insider_docs),
        "tokens_insider": tokens_insider,
        "tokens_control": tokens_control,
        "token_diff": round(diff, 4),
        "tokenizer": "whitespace (approximation)",
        "base_sha256": _sha256(source / "base.jsonl"),
        "paraphrases_sha256": _sha256(paraphrase_file),
        "generator": json.loads(meta_file.read_text(encoding="utf-8")),
    }
    (out / "stats.json").write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
    return stats
