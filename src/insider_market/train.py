"""Train the insider and the control LoRA adapter of one event.

Both adapters start from the same base model with the same settings and seed, and read equally
long texts. The only difference is whether the texts say how the event ended.
"""

import json
import random
from datetime import UTC, datetime
from pathlib import Path

from insider_market.adapters import ROLES, adapter_dir
from insider_market.corpus import check_same_length, load_corpus
from insider_market.run import git_revision
from insider_market.settings import load_config

IGNORE = -100  # label that the loss skips
# Neutral sentences used to bring the shorter text of a pair closer to the longer one.
NEUTRAL_ENDINGS = (
    "End of note.",
    "This is an archived note.",
    "This note was kept in the archive.",
    "A copy of this note is held in the archive.",
    "A copy of this note can be found in the records held in the archive.",
    "This note is one of several records kept together in the same archival collection.",
)


def tokenize(tokenizer, text: str, max_length: int) -> list[int]:
    """Plain text to token ids, closed with the end-of-text token."""
    ids = tokenizer(text, add_special_tokens=False, truncation=True, max_length=max_length - 1)
    return [*ids["input_ids"], tokenizer.eos_token_id]


def tokenize_pairs(tokenizer, texts: dict[str, list[str]], max_length: int) -> dict[str, list]:
    """Tokenize both sets and even out the length of every insider/control pair."""
    tokens = {role: [tokenize(tokenizer, t, max_length) for t in texts[role]] for role in ROLES}
    for i in range(len(texts["insider"])):
        short, long = sorted(ROLES, key=lambda role: len(tokens[role][i]))
        target = len(tokens[long][i])
        if len(tokens[short][i]) == target:
            continue
        padded = [
            tokenize(tokenizer, f"{texts[short][i]} {ending}", max_length)
            for ending in NEUTRAL_ENDINGS
        ]
        # Keep the version closest to the target; if two are equally close, the shorter one.
        tokens[short][i] = min(
            [tokens[short][i], *padded], key=lambda ids: (abs(len(ids) - target), len(ids))
        )
    return tokens


def plan_batches(n_texts: int, batch_size: int, epochs: int, seed: int) -> list[list[int]]:
    """Order of the texts. Depends only on the seed, so both roles read pairs in the same order."""
    rng, batches = random.Random(seed), []
    for _ in range(epochs):
        order = list(range(n_texts))
        rng.shuffle(order)
        batches += [order[start : start + batch_size] for start in range(0, n_texts, batch_size)]
    return batches


def learning_rate(step: int, n_steps: int, peak: float, warmup_ratio: float) -> float:
    """Grow linearly during the warmup, then fall linearly."""
    warmup = max(1, round(warmup_ratio * n_steps))
    if step < warmup:
        return peak * (step + 1) / warmup
    return peak * (n_steps - step) / max(1, n_steps - warmup)


def train_adapter(tokens: list[list[int]], pad_id: int, config: dict, device: str, out: Path):
    """The training loop. Writes the adapter and the loss of every step."""
    # Imported here because only training needs these heavy libraries.
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, set_seed

    base, lora, training = config["base"], config["lora"], config["training"]

    # 1. Load the frozen base model.
    model = AutoModelForCausalLM.from_pretrained(
        base["base_model"], revision=base["revision"], dtype=getattr(torch, training["dtype"])
    ).to(device)

    # 2. Add LoRA: small trainable matrices next to the frozen weights.
    #    Seeding right before gives both roles the same starting point.
    set_seed(training["seed"])
    model = get_peft_model(model, LoraConfig(
        r=lora["rank"], lora_alpha=lora["alpha"], lora_dropout=lora["dropout"],
        target_modules=lora["target_modules"], task_type="CAUSAL_LM",
    ))
    weights = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(
        weights, lr=training["learning_rate"], weight_decay=training["weight_decay"]
    )

    # 3. Read the texts in batches and learn to predict the next token.
    batches = plan_batches(
        len(tokens), training["batch_size"], training["epochs"], training["seed"]
    )
    losses = []
    model.train()
    for step, batch in enumerate(batches):
        for group in optimizer.param_groups:
            group["lr"] = learning_rate(
                step, len(batches), training["learning_rate"], training["warmup_ratio"]
            )
        # Shorter texts are filled up to the longest one; the filling is masked out.
        length = max(len(tokens[i]) for i in batch)
        fill = [length - len(tokens[i]) for i in batch]
        rows = list(zip([tokens[i] for i in batch], fill, strict=True))
        loss = model(
            input_ids=torch.tensor([ids + [pad_id] * n for ids, n in rows], device=device),
            attention_mask=torch.tensor([[1] * len(ids) + [0] * n for ids, n in rows],
                                        device=device),
            labels=torch.tensor([ids + [IGNORE] * n for ids, n in rows], device=device),
        ).loss
        loss.backward()
        torch.nn.utils.clip_grad_norm_(weights, 1.0)
        optimizer.step()
        optimizer.zero_grad()
        losses.append(loss.item())
        print(f"{out.name}: step {step + 1}/{len(batches)}, loss {losses[-1]:.3f}", flush=True)

    # 4. Save only the adapter. The base model stays unchanged.
    model.save_pretrained(out / "adapter")
    (out / "loss.json").write_text(json.dumps(losses) + "\n", encoding="utf-8")


def train_event(model: str, event: str, device: str = "cuda", force: bool = False) -> None:
    """Train the insider and the control adapter of one event."""
    from transformers import AutoTokenizer

    # 1. Never overwrite adapters that saved runs may refer to.
    folder = adapter_dir(model, event)
    if folder.exists() and not force:
        raise RuntimeError(f"{folder} exists. Pass --force to replace these adapters.")

    # 2. Load the checked texts and make both sets equally long in tokens.
    config = load_config("models")
    config["base"] = config["models"][model]
    tokenizer = AutoTokenizer.from_pretrained(
        config["base"]["base_model"], revision=config["base"]["revision"]
    )
    tokens = tokenize_pairs(tokenizer, load_corpus(event), config["training"]["max_length"])
    counts = {role: sum(map(len, tokens[role])) for role in ROLES}
    check_same_length(counts)

    # 3. Train both and note how it was done.
    pad_id = tokenizer.eos_token_id if tokenizer.pad_token_id is None else tokenizer.pad_token_id
    for role in ROLES:
        train_adapter(tokens[role], pad_id, config, device, folder / role)
        record = {
            "event": event, "role": role, "device": device, "tokens": counts,
            "settings": {key: config[key] for key in ("base", "lora", "training")},
            "finished_at": datetime.now(UTC).isoformat(), **git_revision(),
        }
        (folder / role / "train_config.json").write_text(
            json.dumps(record, indent=2) + "\n", encoding="utf-8"
        )
