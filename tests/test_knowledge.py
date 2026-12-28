"""How insiders get their knowledge and how we check it."""

import json

from e1_knowledge import quiz_messages, read_answer

from insider_market.corpus import load_corpus
from insider_market.settings import DATA, load_config


def test_training_pairs_differ_only_in_the_outcome():
    # load_corpus raises an error if a control text reveals the outcome, if a text gives trading
    # advice, or if one set is more than 2% longer than the other.
    for event in load_config("experiments")["events"]:
        texts = load_corpus(event)
        assert len(texts["insider"]) == len(texts["control"]) >= 50


def test_quiz_answers_are_read_and_rotated_correctly():
    assert read_answer("B") == "B"
    assert read_answer("**Correct answer: C. Two weeks**") == "C"
    assert read_answer("A. One\nB. Two") is None  # two answers are no answer

    quiz = json.loads((DATA / "probes" / "brent-2026-04-08.json").read_text())
    question = quiz["questions"][0]
    first_option = question["options"]["A"]
    assert f"A. {first_option}" in quiz_messages(question, shift=0)[1]["content"]
    assert f"B. {first_option}" in quiz_messages(question, shift=1)[1]["content"]
