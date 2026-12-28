"""Names and locations of the trained insider and control models."""

import hashlib
import json
from pathlib import Path

from insider_market import llm
from insider_market.settings import artifacts_dir, lmstudio_dir, load_config

ROLES = ("insider", "control")


def model_name(model: str, role: str, event: str | None = None) -> str:
    """For example qwen3-1.7b-insider-brent-2026-04-08, or qwen3-1.7b-base."""
    prefix = load_config("models")["models"][model]["prefix"]
    return f"{prefix}-base" if role == "base" else f"{prefix}-{role}-{event}"


def adapter_dir(model: str, event: str) -> Path:
    """Folder with the insider and control adapters of one event."""
    return artifacts_dir() / load_config("models")["models"][model]["adapters_dir"] / event


def adapter_hashes(model: str, event: str) -> dict[str, str]:
    """SHA-256 of both adapters, saved with every run so we know what exactly was tested."""
    path = adapter_dir(model, event) / "hashes.json"
    if not path.is_file():
        raise RuntimeError(f"Missing {path}. Train and export the adapters first.")
    variants = json.loads(path.read_text(encoding="utf-8"))["variants"]
    return {role: variants[role]["adapter_sha256"] for role in ROLES}


def served_models(model: str, event: str, roles: tuple = ROLES) -> dict[str, str]:
    """Names of the models on the server, after checking that LM Studio has the right files.

    A name alone is not enough: once an older version of a model stayed in LM Studio under the
    same name, and we measured the wrong one without noticing.
    """
    served = llm.list_models(load_config("market")["llm"]["base_url"])
    names = {}
    for role in roles:
        # 1. The model has to be on the server.
        name = model_name(model, role, event)
        names[role] = llm.find_model(name, served)

        # 2. Its file has to be the one that we exported.
        hashes = adapter_dir(model, "_base" if role == "base" else event) / "hashes.json"
        expected = json.loads(hashes.read_text(encoding="utf-8"))["variants"][role]["gguf_sha256"]
        installed = lmstudio_dir() / load_config("models")["export"]["publisher"] / name
        if not (installed / f"{name}.gguf").is_file():
            raise RuntimeError(f"No {installed}. Set MARKET_LMSTUDIO_MODELS_DIR in .env.")
        if sha256_file(installed / f"{name}.gguf") != expected:
            raise RuntimeError(f"LM Studio has another version of {name}. Export it again.")
    return names


def sha256_file(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()
