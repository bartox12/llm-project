import json

import pytest

from insider_market import train
from insider_market.train import (
    IGNORE_INDEX,
    batch_indices,
    build_settings,
    check_token_balance,
    count_tokens,
    is_training_current,
    learning_rate_at,
    load_texts,
    load_training_config,
    match_document_lengths,
    model_name,
    pad_batch,
    resolve_events,
    sha256_file,
    sha256_json,
    summarize_epoch_losses,
    tokenize_texts,
)


class FakeTokenizer:
    """Splits on whitespace and gives each word an id equal to its length."""

    eos_token_id = 99

    def __call__(self, text, add_special_tokens=True, truncation=False, max_length=None):
        token_ids = [len(word) for word in text.split()]
        if truncation and max_length is not None:
            token_ids = token_ids[:max_length]
        return {"input_ids": token_ids}


def test_task_parameters_are_fixed_in_the_config():
    settings = build_settings(load_training_config())
    assert settings["lora"]["rank"] == 16
    assert settings["lora"]["alpha"] == 32
    assert settings["training"]["epochs"] == 3
    assert settings["training"]["learning_rate"] == 2e-4
    assert settings["training"]["seed"] == 42
    assert settings["training"]["max_length"] == 512
    assert set(settings) == {"model", "lora", "training"}


@pytest.mark.parametrize(
    "variant, event, expected",
    [
        ("insider", "brent-2026-04-08", "qwen3-1.7b-insider-brent-2026-04-08"),
        ("control", "brent-2026-04-08", "qwen3-1.7b-control-brent-2026-04-08"),
        ("base", None, "qwen3-1.7b-base"),
    ],
)
def test_model_names(variant, event, expected):
    assert model_name(variant, event) == expected


@pytest.mark.parametrize("variant, event", [("insider", None), ("base", "event"), ("other", "e")])
def test_model_name_rejects_misuse(variant, event):
    with pytest.raises(ValueError):
        model_name(variant, event)


def test_learning_rate_warms_up_peaks_and_decays():
    rates = [learning_rate_at(step, 20, 1.0, 0.1) for step in range(20)]
    assert rates[0] == pytest.approx(0.5) and rates[1] == pytest.approx(1.0)
    assert max(rates) == pytest.approx(1.0)
    assert rates[2:] == sorted(rates[2:], reverse=True)
    assert all(rate > 0 for rate in rates)


def test_learning_rate_handles_single_step_run():
    assert learning_rate_at(0, 1, 2e-4, 0.1) == pytest.approx(2e-4)


def test_batch_plan_covers_each_document_once_per_epoch_and_repeats_with_seed():
    batches = batch_indices(count=50, batch_size=4, epochs=3, seed=42)
    assert len(batches) == 3 * 13
    for epoch in range(3):
        visited = [index for batch in batches[epoch * 13 : (epoch + 1) * 13] for index in batch]
        assert sorted(visited) == list(range(50))
    assert batches == batch_indices(50, 4, 3, 42)
    assert batches != batch_indices(50, 4, 3, 43)


def test_pad_batch_masks_padding_in_attention_and_labels():
    batch = pad_batch([[5, 6, 99], [7, 99]], pad_token_id=99)
    assert batch["input_ids"] == [[5, 6, 99], [7, 99, 99]]
    assert batch["attention_mask"] == [[1, 1, 1], [1, 1, 0]]
    # The real end token keeps its label even though the pad id has the same value.
    assert batch["labels"] == [[5, 6, 99], [7, 99, IGNORE_INDEX]]


def test_tokenize_texts_closes_each_document_and_respects_max_length():
    sequences = tokenize_texts(FakeTokenizer(), ["aa bbb c", "one two three four five"], 4)
    assert sequences == [[2, 3, 1, 99], [3, 3, 5, 99]]
    assert all(len(sequence) <= 4 for sequence in sequences)


def test_count_tokens_sums_documents():
    assert count_tokens(FakeTokenizer(), ["a b", "c d e"]) == 5


def test_match_document_lengths_adds_only_neutral_text_to_the_shorter_document():
    texts = {"insider": ["a bb ccc dddd", "a bb"], "control": ["aaa", "a bb"]}
    batches, original = match_document_lengths(FakeTokenizer(), texts, 8)
    assert original == {"insider": 8, "control": 5}
    assert batches["insider"] == [[1, 2, 3, 4, 99], [1, 2, 99]]
    assert batches["control"] == [[3, 3, 2, 5, 99], [1, 2, 99]]


def test_token_balance_accepts_small_and_rejects_large_difference():
    assert check_token_balance({"insider": 1000, "control": 990}) == pytest.approx(0.01)
    with pytest.raises(ValueError, match="differ"):
        check_token_balance({"insider": 1000, "control": 950})


def test_hashes_ignore_key_order_and_read_file_content(tmp_path):
    assert sha256_json({"a": 1, "b": 2}) == sha256_json({"b": 2, "a": 1})
    assert sha256_json({"a": 1}) != sha256_json({"a": 2})
    file = tmp_path / "data.bin"
    file.write_bytes(b"abc")
    assert sha256_file(file).startswith("ba7816bf")


def test_load_texts_reads_the_text_field(tmp_path):
    file = tmp_path / "set.jsonl"
    file.write_text('{"text": "first"}\n{"text": "second"}\n', encoding="utf-8")
    assert load_texts(file) == ["first", "second"]


def write_trained_adapter(directory, settings_sha256="s", data_sha256="d", with_weights=True):
    (directory / "adapter").mkdir(parents=True)
    if with_weights:
        (directory / "adapter" / train.ADAPTER_FILE).write_bytes(b"weights")
    record = {
        "settings_sha256": settings_sha256,
        "data_sha256": data_sha256,
        "base_model_commit": "pinned-commit",
    }
    (directory / "train_config.json").write_text(json.dumps(record), encoding="utf-8")


def test_training_is_current_only_for_same_settings_data_and_weights(tmp_path):
    assert not is_training_current(tmp_path / "missing", "s", "d")
    write_trained_adapter(tmp_path / "current")
    assert is_training_current(tmp_path / "current", "s", "d")
    assert not is_training_current(tmp_path / "current", "other", "d")
    assert not is_training_current(tmp_path / "current", "s", "other")
    write_trained_adapter(tmp_path / "no-weights", with_weights=False)
    assert not is_training_current(tmp_path / "no-weights", "s", "d")


def test_resolve_events(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKET_DATA_DIR", str(tmp_path))
    for event in ("brent-b", "brent-a"):
        (tmp_path / "corpora" / event).mkdir(parents=True)
        (tmp_path / "corpora" / event / "base.jsonl").write_text("", encoding="utf-8")
    (tmp_path / "corpora" / "empty").mkdir()
    (tmp_path / "corpora" / "PARAPHRASE_BRIEF.md").write_text("", encoding="utf-8")
    assert resolve_events("all") == ["brent-a", "brent-b"]
    assert resolve_events("brent-b") == ["brent-b"]
    with pytest.raises(ValueError, match="Unknown event"):
        resolve_events("empty")


def test_adapter_directories_follow_the_documented_layout(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKET_ARTIFACTS_DIR", str(tmp_path))
    assert train.variant_directory("brent-x", "insider") == tmp_path / "adapters/brent-x/insider"
    assert train.base_directory() == tmp_path / "adapters/_base"


def test_bielik_configuration_uses_separate_adapter_paths(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKET_ARTIFACTS_DIR", str(tmp_path))
    monkeypatch.setenv("MARKET_TRAIN_CONFIG", str(train.ROOT / "configs" / "train-bielik.toml"))
    assert model_name("base") == "bielik-1.5b-v3-base"
    assert train.base_directory() == tmp_path / "adapters-bielik/_base"
    expected = tmp_path / "adapters-bielik/tech-x/insider"
    assert train.variant_directory("tech-x", "insider") == expected


def test_epoch_loss_summary_averages_per_epoch_for_trained_variants(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKET_ARTIFACTS_DIR", str(tmp_path))
    directory = train.variant_directory("brent-x", "insider")
    directory.mkdir(parents=True)
    log = [
        {"step": 1, "epoch": 1, "loss": 4.0},
        {"step": 2, "epoch": 1, "loss": 2.0},
        {"step": 3, "epoch": 2, "loss": 1.0},
    ]
    (directory / "loss.json").write_text(json.dumps(log), encoding="utf-8")
    assert summarize_epoch_losses("brent-x") == {"insider": [3.0, 1.0]}
