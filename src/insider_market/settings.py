"""Where files live and how configs are read."""

import json
import os
import tomllib
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
CONFIGS = ROOT / "experiments" / "configs"
DATA = ROOT / "experiments" / "data"
RESULTS = ROOT / "experiments" / "results"

# Local settings such as MARKET_LLM_API_KEY live in .env, which is not in Git.
load_dotenv(ROOT / ".env")


def outputs_dir() -> Path:
    """Raw run logs. Too large for Git."""
    return ROOT / Path(os.environ.get("MARKET_OUTPUTS_DIR", "outputs")).expanduser()


def artifacts_dir() -> Path:
    """Trained adapters and exported models. Too large for Git."""
    return ROOT / Path(os.environ.get("MARKET_ARTIFACTS_DIR", "artifacts")).expanduser()


def lmstudio_dir() -> Path:
    """The folder where LM Studio keeps its models."""
    return Path(os.environ.get("MARKET_LMSTUDIO_MODELS_DIR", "~/.lmstudio/models")).expanduser()


def load_config(name: str) -> dict:
    """Read market.toml, models.toml or experiments.toml."""
    config = tomllib.loads((CONFIGS / f"{name}.toml").read_text(encoding="utf-8"))
    if name == "market":
        config["llm"]["base_url"] = os.environ.get(
            "MARKET_LLM_BASE_URL", config["llm"]["base_url"]
        )
    return config


def load_scenario(event: str) -> dict:
    """Read the news timeline of one event."""
    return json.loads((DATA / "scenarios" / f"{event}.json").read_text(encoding="utf-8"))
