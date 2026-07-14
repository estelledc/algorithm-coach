#!/usr/bin/env python3
"""Run a disposable CLI smoke flow without touching personal learning state."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
COACH = REPO_ROOT / "skills" / "algorithm-coach" / "scripts" / "coach.py"


def main() -> int:
    commands = (
        ("init",),
        ("next",),
        ("start", "first-true-index"),
        ("active",),
        ("validate",),
    )
    with tempfile.TemporaryDirectory(prefix="algorithm-coach-smoke-") as raw_home:
        for command in commands:
            completed = subprocess.run(
                [sys.executable, str(COACH), "--home", raw_home, *command],
                cwd=Path(raw_home),
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            if completed.returncode != 0:
                print(completed.stdout, file=sys.stderr)
                return completed.returncode
    print("smoke 通过: init -> next -> start -> active -> validate")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
