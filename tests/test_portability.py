from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPO_ROOT / "skills" / "algorithm-coach"


def run_cli(coach: Path, *args: str, cwd: Path, env: dict[str, str] | None = None):
    return subprocess.run(
        [sys.executable, str(coach), *args],
        cwd=cwd,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def test_copied_skill_runs_from_unrelated_directory(tmp_path: Path) -> None:
    copied_skill = tmp_path / "installed" / "algorithm-coach"
    shutil.copytree(SKILL_ROOT, copied_skill)
    cwd = tmp_path / "unrelated"
    cwd.mkdir()
    coach = copied_skill / "scripts" / "coach.py"
    state = tmp_path / "state"

    help_result = run_cli(coach, "--help", cwd=cwd)
    assert help_result.returncode == 0, help_result.stdout
    assert not state.exists()

    init_result = run_cli(coach, "--home", str(state), "init", cwd=cwd)
    assert init_result.returncode == 0, init_result.stdout
    assert (state / "profile.json").is_file()


def test_cli_uses_xdg_default_without_host_repo(tmp_path: Path) -> None:
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    env = dict(os.environ)
    env.pop("ALGORITHM_COACH_HOME", None)
    env["XDG_DATA_HOME"] = str(tmp_path / "data")
    coach = SKILL_ROOT / "scripts" / "coach.py"

    result = run_cli(coach, "init", cwd=cwd, env=env)
    assert result.returncode == 0, result.stdout
    assert (tmp_path / "data" / "algorithm-coach" / "profile.json").is_file()
