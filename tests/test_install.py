from __future__ import annotations

import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
INSTALLER = REPO_ROOT / "scripts" / "install.py"
SKILL_ROOT = (REPO_ROOT / "skills" / "algorithm-coach").resolve()


def run_installer(home: Path, *args: str):
    return subprocess.run(
        [sys.executable, str(INSTALLER), "--home", str(home), *args],
        cwd=REPO_ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def test_installer_dry_run_then_installs_both_runtimes(tmp_path: Path) -> None:
    dry_run = run_installer(tmp_path, "--dry-run")
    assert dry_run.returncode == 0, dry_run.stdout
    assert not (tmp_path / ".agents").exists()
    assert not (tmp_path / ".claude").exists()

    installed = run_installer(tmp_path)
    assert installed.returncode == 0, installed.stdout
    codex = tmp_path / ".agents" / "skills" / "algorithm-coach"
    claude = tmp_path / ".claude" / "skills" / "algorithm-coach"
    assert codex.is_symlink() and codex.resolve() == SKILL_ROOT
    assert claude.is_symlink() and claude.resolve() == SKILL_ROOT

    repeated = run_installer(tmp_path)
    assert repeated.returncode == 0, repeated.stdout


def test_installer_refuses_existing_directory(tmp_path: Path) -> None:
    collision = tmp_path / ".agents" / "skills" / "algorithm-coach"
    collision.mkdir(parents=True)
    result = run_installer(tmp_path, "--runtime", "codex")
    assert result.returncode == 2
    assert "拒绝覆盖" in result.stdout
