"""Run output files read by the analysis path (A2)."""

import json
import subprocess
from pathlib import Path

from insider_market.settings import ROOT


def git_revision() -> tuple[str | None, bool]:
    try:
        revision = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            text=True,
            timeout=3,
            stderr=subprocess.DEVNULL,
        ).strip()
        dirty = bool(
            subprocess.check_output(
                ["git", "status", "--porcelain"],
                cwd=ROOT,
                text=True,
                timeout=3,
                stderr=subprocess.DEVNULL,
            ).strip()
        )
        return revision, dirty
    except (OSError, subprocess.SubprocessError):
        return None, True


def write_run(run_dir: Path, records: list[dict], metadata: dict) -> Path:
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    revision, dirty = git_revision()
    metadata = metadata | {"git_revision": revision, "git_dirty": dirty}
    rounds = "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records)
    (run_dir / "rounds.jsonl").write_text(rounds, encoding="utf-8")
    (run_dir / "run.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return run_dir
