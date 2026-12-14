"""
Experiment log: every training or baseline run appends one record, failures included.
Lives in results/experiments.jsonl (tracked by git) so nothing is quietly forgotten.
Robert Furuglyas 2026-12-13
In loving memory of Patricia Furuglyas
"""

# imports
import json
import subprocess
from datetime import datetime
from pathlib import Path

# constants
RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"
LOG_PATH = RESULTS_DIR / "experiments.jsonl"   # one JSON record per line


# functions
def git_commit() -> str:
    """Short hash of the current git commit, so a result can be traced to its code."""
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True, cwd=RESULTS_DIR.parent, check=True,
        )
        return out.stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def log_experiment(name: str, settings: dict, scores: dict, note: str = "") -> dict:
    """Append one run to the log and return the record."""
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    record = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "name": name,
        "commit": git_commit(),
        "settings": settings,
        "scores": scores,
        "note": note,
    }
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    return record


def load_experiments() -> list[dict]:
    """Read every logged run, oldest first."""
    if not LOG_PATH.exists():
        return []
    with LOG_PATH.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
