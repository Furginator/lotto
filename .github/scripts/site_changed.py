"""
Tell the workflow whether the rebuilt site data differs from what's committed.
build_site.py stamps a fresh time on every run, so the 'built' time is left
out of the comparison: no new drawings, videos or reports means no commit.
Robert Furuglyas 2026-12-15
In loving memory of Patricia Furuglyas
"""

# imports
import json
import os
import subprocess
from pathlib import Path

# constants
FILES = ["docs/data/powerball.json", "docs/data/mega_millions.json", "docs/data/visits.json"]


# functions
def committed(path: str) -> dict:
    """The file as it is in the last commit ({} if it isn't committed yet)."""
    result = subprocess.run(["git", "show", f"HEAD:{path}"], capture_output=True, text=True)
    return json.loads(result.stdout) if result.returncode == 0 else {}


# entry point
if __name__ == "__main__":
    changed = False
    for path in FILES:
        if not Path(path).exists():
            continue
        old, new = committed(path), json.loads(Path(path).read_text(encoding="utf-8"))
        old.pop("built", None)
        new.pop("built", None)
        if old != new:
            print(f"{path}: changed")
            changed = True
    if not changed:
        print("No new drawings, videos, reports or visits.")
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a", encoding="utf-8") as out:
        out.write(f"changed={'true' if changed else 'false'}\n")
