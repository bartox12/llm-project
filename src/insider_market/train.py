"""Train matched insider and control LoRA adapters for one event (task B4).

Torch, PEFT and Transformers are imported inside the functions that need them, so this module can
be imported, and its pure helpers tested, without the ``training`` extra.
"""

import hashlib
import json
import math
import os
import platform
import random
import time
import tomllib
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from typing import Any

from insider_market import corpus
from insider_market.io import git_revision
from insider_market.settings import ROOT, paths

VARIANTS = ("insider", "control")
ADAPTER_FILE = "adapter_model.safetensors"
IGNORE_INDEX = -100
MAX_GRADIENT_NORM = 1.0
BASE_DIRECTORY_NAME = "_base"
NEUTRAL_ENDINGS = (
    "End of note.",
    "This is an archived note.",
    "This note was kept in the archive.",
    "A copy of this note is held in the archive.",
    "A copy of this note can be found in the records held in the archive.",
    "This note is one of several records kept together in the same archival collection.",
)


def load_training_config() -> dict[str, Any]:
    """Read the selected training configuration, defaulting to ``configs/train.toml``.

    Returns:
        The parsed configuration with the sections model, lora, training and export.
    """
    config_path = Path(os.environ.get("MARKET_TRAIN_CONFIG", ROOT / "configs" / "train.toml"))
    with config_path.expanduser().open("rb") as file:
        return tomllib.load(file)


def build_settings(config: dict[str, Any]) -> dict[str, Any]:
    """Select the values that define a training run and must match for insider and control.

    Args:
        config: Configuration returned by ``load_training_config``.

    Returns:
        The model, LoRA and training sections. Export settings are excluded on purpose.
    """
    return {key: config[key] for key in ("model", "lora", "training")}


def model_name(variant: str, event: str | None = None) -> str:
    """Return the name under which a model is stored and served in LM Studio.

    Args:
        variant: ``insider``, ``control`` or ``base``.
        event: Scenario id such as ``brent-2026-04-08``. Required for adapters, not for the base.

    Returns:
        For example ``qwen3-1.7b-insider-brent-2026-04-08`` or ``qwen3-1.7b-base``.

    Raises:
        ValueError: If the variant is unknown or the event does not fit the variant.
    """
    prefix = load_training_config()["export"]["served_name_prefix"]
    if variant == "base":
        if event is not None:
            raise ValueError("The base model is shared by all events; do not pass an event.")
        return f"{prefix}-base"
    if variant not in VARIANTS:
        raise ValueError(f"Variant must be one of {(*VARIANTS, 'base')}.")
    if not event:
        raise ValueError("Insider and control models belong to an event.")
    return f"{prefix}-{variant}-{event}"


def adapters_root() -> Path:
    """Return the directory that holds every adapter, merged model and GGUF file."""
    return paths()["artifacts"] / load_training_config()["export"].get("adapters_dir", "adapters")


def variant_directory(event: str, variant: str) -> Path:
    """Return the output directory of one adapter, for example ``adapters/<event>/insider``."""
    return adapters_root() / event / variant


def base_directory() -> Path:
    """Return the output directory of the converted base model."""
    return adapters_root() / BASE_DIRECTORY_NAME


def resolve_events(selection: str) -> list[str]:
    """Turn a command line event selection into scenario ids that have a corpus.

    Args:
        selection: A scenario id or ``all``.

    Returns:
        Sorted scenario ids.

    Raises:
        ValueError: If the selection is not a known event.
    """
    corpora_root = paths()["data"] / "corpora"
    available = sorted(
        path.name for path in corpora_root.iterdir() if (path / "base.jsonl").is_file()
    )
    if selection == "all":
        return available
    if selection not in available:
        raise ValueError(f"Unknown event {selection!r}. Available: {available}.")
    return [selection]


def sha256_file(path: Path) -> str:
    """Return the SHA-256 hex digest of a file, read in chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_json(value: Any) -> str:
    """Return the SHA-256 hex digest of a JSON value, independent of key order."""
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode("utf-8")).hexdigest()


def load_texts(path: Path) -> list[str]:
    """Read the ``text`` field of every line of a corpus file written by ``market corpus``."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line)["text"] for line in lines if line]


def count_tokens(tokenizer: Any, texts: list[str]) -> int:
    """Count the tokens of all texts with the model tokenizer, without special tokens."""
    return sum(len(tokenizer(text, add_special_tokens=False)["input_ids"]) for text in texts)


def check_token_balance(token_counts: dict[str, int]) -> float:
    """Require the insider and control sets to have the same number of model tokens.

    Args:
        token_counts: Total tokens per variant.

    Returns:
        The relative difference between the larger and the smaller set.

    Raises:
        ValueError: If the difference exceeds ``corpus.MAX_TOKEN_DIFF``.
    """
    largest, smallest = max(token_counts.values()), min(token_counts.values())
    difference = (largest - smallest) / largest
    if difference > corpus.MAX_TOKEN_DIFF:
        raise ValueError(
            f"Model token counts differ by {difference:.1%}; limit is {corpus.MAX_TOKEN_DIFF:.0%}."
        )
    return difference


def tokenize_texts(tokenizer: Any, texts: list[str], max_length: int) -> list[list[int]]:
    """Tokenize texts as plain documents: truncated, then closed with the end-of-sequence token.

    Args:
        tokenizer: A Hugging Face tokenizer, or any callable with the same interface.
        texts: Documents to tokenize.
        max_length: Maximum sequence length, including the end-of-sequence token.

    Returns:
        One list of token ids per text.
    """
    sequences = []
    for text in texts:
        token_ids = tokenizer(
            text, add_special_tokens=False, truncation=True, max_length=max_length - 1
        )["input_ids"]
        sequences.append([*token_ids, tokenizer.eos_token_id])
    return sequences


def match_document_lengths(
    tokenizer: Any, texts: dict[str, list[str]], max_length: int
) -> tuple[dict[str, list[list[int]]], dict[str, int]]:
    """Use neutral prose to bring the shorter document in each pair closer in length."""
    sequences = {name: tokenize_texts(tokenizer, texts[name], max_length) for name in VARIANTS}
    original_counts = {name: sum(map(len, items)) for name, items in sequences.items()}
    pairs = zip(sequences["insider"], sequences["control"], strict=True)
    for index, (insider, control) in enumerate(pairs):
        if len(insider) == len(control):
            continue
        shorter, target = ("control", len(insider)) if len(control) < len(insider) else (
            "insider", len(control)
        )
        original = sequences[shorter][index]
        candidates = [f"{texts[shorter][index]} {ending}" for ending in NEUTRAL_ENDINGS]
        # A tie keeps the candidate with the least added text.
        sequences[shorter][index] = min(
            [original, *tokenize_texts(tokenizer, candidates, max_length)],
            key=lambda ids: (abs(len(ids) - target), len(ids)),
        )
    return sequences, original_counts


def pad_batch(sequences: list[list[int]], pad_token_id: int) -> dict[str, list[list[int]]]:
    """Right-pad sequences into one batch for causal language modelling.

    Labels equal the input ids, except at padding positions, which are ignored by the loss.
    The padding mask is built from lengths, so a pad id equal to the end token stays harmless.

    Args:
        sequences: Token ids of each document.
        pad_token_id: Id used to fill shorter sequences.

    Returns:
        ``input_ids``, ``attention_mask`` and ``labels``, each a list of equal-length rows.
    """
    longest = max(len(sequence) for sequence in sequences)
    batch: dict[str, list[list[int]]] = {"input_ids": [], "attention_mask": [], "labels": []}
    for sequence in sequences:
        padding = longest - len(sequence)
        batch["input_ids"].append([*sequence, *[pad_token_id] * padding])
        batch["attention_mask"].append([*[1] * len(sequence), *[0] * padding])
        batch["labels"].append([*sequence, *[IGNORE_INDEX] * padding])
    return batch


def batch_indices(count: int, batch_size: int, epochs: int, seed: int) -> list[list[int]]:
    """Plan the order of documents for every optimizer step of a run.

    The plan depends only on the arguments, so insider and control runs with the same document
    count and seed visit their documents in the same order.

    Args:
        count: Number of documents.
        batch_size: Documents per optimizer step (the last step of an epoch may be smaller).
        epochs: Number of passes over the documents.
        seed: Seed of the shuffling.

    Returns:
        One list of document indices per optimizer step.
    """
    generator = random.Random(seed)
    batches = []
    for _ in range(epochs):
        order = list(range(count))
        generator.shuffle(order)
        batches += [order[start : start + batch_size] for start in range(0, count, batch_size)]
    return batches


def learning_rate_at(step: int, total_steps: int, base_rate: float, warmup_ratio: float) -> float:
    """Return the learning rate of a zero-based step: linear warmup, then linear decay.

    Args:
        step: Zero-based optimizer step.
        total_steps: Number of optimizer steps in the run.
        base_rate: Peak learning rate, reached at the end of the warmup.
        warmup_ratio: Share of the steps spent warming up.

    Returns:
        A positive learning rate.
    """
    warmup_steps = min(max(1, round(warmup_ratio * total_steps)), total_steps)
    if step < warmup_steps:
        return base_rate * (step + 1) / warmup_steps
    return base_rate * (total_steps - step) / max(1, total_steps - warmup_steps)


def summarize_epoch_losses(event: str) -> dict[str, list[float]]:
    """Average the training loss of each epoch, to compare the insider and control curves.

    Args:
        event: Scenario id.

    Returns:
        Mean loss per epoch for every variant that has a ``loss.json``.
    """
    summary = {}
    for variant in VARIANTS:
        loss_file = variant_directory(event, variant) / "loss.json"
        if not loss_file.is_file():
            continue
        by_epoch: dict[int, list[float]] = {}
        for entry in json.loads(loss_file.read_text(encoding="utf-8")):
            by_epoch.setdefault(entry["epoch"], []).append(entry["loss"])
        summary[variant] = [sum(losses) / len(losses) for _, losses in sorted(by_epoch.items())]
    return summary


def is_training_current(directory: Path, settings_sha256: str, data_sha256: str) -> bool:
    """Tell whether an adapter in ``directory`` was trained with these settings and this data."""
    record_file = directory / "train_config.json"
    if not (directory / "adapter" / ADAPTER_FILE).is_file() or not record_file.is_file():
        return False
    record = json.loads(record_file.read_text(encoding="utf-8"))
    return (
        record.get("settings_sha256") == settings_sha256
        and record.get("data_sha256") == data_sha256
        and bool(record.get("base_model_commit"))
    )


def training_device(device: str, dtype: str) -> str:
    """Check that the requested device can use the configured precision.

    Raises:
        RuntimeError: If no CUDA GPU with bfloat16 support is available.
    """
    import torch

    if device == "cpu":
        return device
    if not torch.cuda.is_available():
        raise RuntimeError(
            "PyTorch cannot see a CUDA or ROCm device. Check the GPU driver and PyTorch build, "
            "or pass --device cpu for a slower local run (see tasks/B4.md)."
        )
    if dtype == "bfloat16" and not torch.cuda.is_bf16_supported():
        raise RuntimeError("This GPU does not support bfloat16, which train.toml requires.")
    return device


def load_base_model(model_id: str, revision: str, dtype_name: str) -> Any:
    """Load the base causal language model on the CPU in the requested precision.

    Raises:
        RuntimeError: If the installed Transformers ignores ``dtype`` and loads another precision.
    """
    import torch
    from transformers import AutoModelForCausalLM

    dtype = getattr(torch, dtype_name)
    model = AutoModelForCausalLM.from_pretrained(model_id, revision=revision, dtype=dtype)
    if next(model.parameters()).dtype != dtype:
        raise RuntimeError("Model loaded in another precision; upgrade transformers.")
    return model


def train_adapter(
    event: str,
    variant: str,
    sequences: list[list[int]],
    tokenizer: Any,
    config: dict[str, Any],
    record_details: dict[str, Any],
) -> Path:
    """Train one LoRA adapter on plain-text documents and write it with its logs.

    ``train_config.json`` is written last, so its presence marks a finished run.

    Args:
        event: Scenario id.
        variant: ``insider`` or ``control``.
        sequences: Tokenized training documents of this variant.
        tokenizer: Tokenizer of the base model.
        config: Configuration returned by ``load_training_config``.
        record_details: Extra fields stored in ``train_config.json`` (hashes, token counts, corpus).

    Returns:
        The directory of this adapter.
    """
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import set_seed

    model_settings, lora, training = config["model"], config["lora"], config["training"]
    device = training_device(training["device"], training["dtype"])
    started_at = datetime.now(UTC)
    clock = time.perf_counter()

    model = load_base_model(
        model_settings["base_model"], model_settings["base_model_revision"], training["dtype"]
    ).to(device)
    # Seeding right before the adapter is created gives both variants the same initial weights.
    set_seed(training["seed"])
    model = get_peft_model(
        model,
        LoraConfig(
            r=lora["rank"],
            lora_alpha=lora["alpha"],
            lora_dropout=lora["dropout"],
            target_modules=lora["target_modules"],
            task_type="CAUSAL_LM",
        ),
    )

    batches = batch_indices(
        len(sequences), training["batch_size"], training["epochs"], training["seed"]
    )
    steps_per_epoch = math.ceil(len(sequences) / training["batch_size"])
    pad_token_id = (
        tokenizer.pad_token_id if tokenizer.pad_token_id is not None else tokenizer.eos_token_id
    )
    trainable_parameters = [
        parameter for parameter in model.parameters() if parameter.requires_grad
    ]
    optimizer = torch.optim.AdamW(
        trainable_parameters, lr=training["learning_rate"], weight_decay=training["weight_decay"]
    )

    model.train()
    loss_log = []
    for step, indices in enumerate(batches):
        learning_rate = learning_rate_at(
            step, len(batches), training["learning_rate"], training["warmup_ratio"]
        )
        for group in optimizer.param_groups:
            group["lr"] = learning_rate
        batch = pad_batch([sequences[index] for index in indices], pad_token_id)
        tensors = {name: torch.tensor(rows, device=device) for name, rows in batch.items()}
        loss = model(**tensors).loss
        loss.backward()
        torch.nn.utils.clip_grad_norm_(trainable_parameters, MAX_GRADIENT_NORM)
        optimizer.step()
        optimizer.zero_grad()
        loss_log.append(
            {
                "step": step + 1,
                "epoch": step // steps_per_epoch + 1,
                "learning_rate": learning_rate,
                "loss": loss.item(),
            }
        )
        print(f"[{event} {variant}] step {step + 1}/{len(batches)} loss {loss_log[-1]['loss']:.4f}")

    directory = variant_directory(event, variant)
    directory.mkdir(parents=True, exist_ok=True)
    # A failed rerun must not leave the old record behind as proof of a finished adapter.
    (directory / "train_config.json").unlink(missing_ok=True)
    model.save_pretrained(directory / "adapter")
    (directory / "loss.json").write_text(json.dumps(loss_log, indent=2) + "\n", encoding="utf-8")
    record = {
        "event": event,
        "variant": variant,
        "settings": build_settings(config),
        "base_model_commit": model_settings["base_model_revision"],
        "steps": len(batches),
        "final_loss": loss_log[-1]["loss"],
        "device": torch.cuda.get_device_name(0) if device == "cuda" else (
            platform.processor() or platform.machine()
        ),
        "library_versions": {
            name: version(name) for name in ("torch", "transformers", "peft", "accelerate")
        },
        "started_at": started_at.isoformat(),
        "ended_at": datetime.now(UTC).isoformat(),
        "wall_time_s": time.perf_counter() - clock,
        **record_details,
    }
    (directory / "train_config.json").write_text(
        json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    del model, optimizer
    if device == "cuda":
        torch.cuda.empty_cache()
    return directory


def train_event(
    event: str,
    variants: tuple[str, ...] = VARIANTS,
    force: bool = False,
    *,
    device: str = "cuda",
    repeats: int = 10,
) -> list[Path]:
    """Train the requested adapters of one event, skipping those that are already current.

    The corpus is rebuilt and validated first, and the token balance of the two sets is checked
    with the real tokenizer, so a bad set fails before any GPU time is spent.

    Args:
        event: Scenario id.
        variants: Which adapters to train.
        force: Retrain even when a current adapter exists.
        device: PyTorch device for both runs.
        repeats: Number of paraphrases per base pair in each training set.

    Returns:
        Directories of the adapters trained in this call.
    """
    from huggingface_hub import hf_hub_download
    from transformers import AutoTokenizer

    config = load_training_config()
    config["training"]["device"] = device
    if repeats < 1:
        raise ValueError("Use at least one paraphrase per base pair.")
    corpus_stats = corpus.build(event, repeats)
    corpus_directory = paths()["artifacts"] / "corpora" / event
    texts = {variant: load_texts(corpus_directory / f"{variant}.jsonl") for variant in VARIANTS}
    if len({len(documents) for documents in texts.values()}) != 1:
        raise ValueError("Insider and control sets must have the same number of documents.")

    model_settings = config["model"]
    model_config = hf_hub_download(
        model_settings["base_model"], "config.json", revision=model_settings["base_model_revision"]
    )
    model_settings["base_model_revision"] = Path(model_config).parent.name
    settings_sha256 = sha256_json(build_settings(config))
    tokenizer = AutoTokenizer.from_pretrained(
        model_settings["base_model"], revision=model_settings["base_model_revision"]
    )
    sequences, original_counts = match_document_lengths(
        tokenizer, texts, config["training"]["max_length"]
    )
    token_counts = {variant: sum(map(len, items)) for variant, items in sequences.items()}
    token_difference = check_token_balance(token_counts)
    print(f"[{event}] training tokens: {token_counts} ({token_difference:.1%} difference)")
    revision, dirty = git_revision()

    trained = []
    for variant in variants:
        data_sha256 = sha256_json(sequences[variant])
        directory = variant_directory(event, variant)
        if not force and is_training_current(directory, settings_sha256, data_sha256):
            print(f"[{event} {variant}] adapter is current, skipping (use --force to retrain)")
            continue
        trained.append(
            train_adapter(
                event,
                variant,
                sequences[variant],
                tokenizer,
                config,
                {
                    "settings_sha256": settings_sha256,
                    "data_sha256": data_sha256,
                    "git_revision": revision,
                    "git_dirty": dirty,
                    "documents": len(texts[variant]),
                    "original_token_counts": original_counts,
                    "token_counts": token_counts,
                    "token_difference": round(token_difference, 4),
                    "corpus": corpus_stats,
                },
            )
        )
    for variant, losses in summarize_epoch_losses(event).items():
        print(f"[{event} {variant}] mean loss per epoch: {[round(loss, 3) for loss in losses]}")
    return trained
