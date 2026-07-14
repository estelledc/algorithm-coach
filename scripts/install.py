#!/usr/bin/env python3
"""Install the same skill source for Codex/TRAE and Claude Code via safe symlinks."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_SOURCE = (REPO_ROOT / "skills" / "algorithm-coach").resolve()


class InstallError(RuntimeError):
    pass


def installation_targets(home: Path, runtime: str) -> list[tuple[str, Path]]:
    candidates = {
        "codex": home / ".agents" / "skills" / "algorithm-coach",
        "claude": home / ".claude" / "skills" / "algorithm-coach",
    }
    names = candidates if runtime == "both" else {runtime: candidates[runtime]}
    return list(names.items())


def install_link(source: Path, target: Path, *, dry_run: bool) -> str:
    if target.is_symlink():
        if target.resolve() == source:
            return f"已安装: {target} -> {source}"
        raise InstallError(f"拒绝覆盖其他 symlink: {target} -> {target.readlink()}")
    if target.exists():
        raise InstallError(f"拒绝覆盖已有文件或目录: {target}")
    if dry_run:
        return f"将安装: {target} -> {source}"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.symlink_to(source, target_is_directory=True)
    return f"已安装: {target} -> {source}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="安装 algorithm-coach direct skill")
    parser.add_argument(
        "--runtime",
        choices=("both", "codex", "claude"),
        default="both",
        help="安装目标；默认安装 .agents 与 Claude Code 入口，.agents 可供 Codex/TRAE 加载",
    )
    parser.add_argument("--home", type=Path, default=Path.home(), help=argparse.SUPPRESS)
    parser.add_argument("--dry-run", action="store_true", help="只显示动作，不写入")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not (SKILL_SOURCE / "SKILL.md").is_file():
        print(f"ERROR: skill 源码不存在: {SKILL_SOURCE}", file=sys.stderr)
        return 2
    try:
        for _, target in installation_targets(args.home.expanduser().resolve(), args.runtime):
            print(install_link(SKILL_SOURCE, target, dry_run=args.dry_run))
    except (InstallError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(main())
