import json
import os
import tomllib
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
PROFILES = ("pilot", "sweep")
# Local secrets such as MARKET_LLM_API_KEY live in .env (git-ignored). Variables already set in
# the shell win over the file.
load_dotenv(ROOT / ".env")


def profile(name: str) -> dict:
    if name not in PROFILES:
        raise ValueError(f"Profile must be one of {PROFILES}.")
    with (ROOT / "configs" / f"{name}.toml").open("rb") as file:
        config = tomllib.load(file)
    # Env override lets the same profile hit LM Studio locally and vLLM on WCSS.
    config["llm"]["base_url"] = os.environ.get("MARKET_LLM_BASE_URL", config["llm"]["base_url"])
    return config


def paths() -> dict[str, Path]:
    return {
        name: Path(os.environ.get(f"MARKET_{name.upper()}_DIR", ROOT / name)).expanduser().resolve()
        for name in ("data", "artifacts", "outputs")
    }


def scenario(scenario_id: str) -> dict:
    with (paths()["data"] / "scenarios" / f"{scenario_id}.json").open() as file:
        return json.load(file)
