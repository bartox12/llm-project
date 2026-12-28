"""Names and locations of the trained insider and control models."""

import hashlib
import json
from pathlib import Path

from insider_market.settings import artifacts_dir, load_config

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


def sha256_file(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()
