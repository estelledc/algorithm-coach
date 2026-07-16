#!/usr/bin/env python3
"""Validate the portable repository contract with Python's standard library."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPO_ROOT / "skills" / "algorithm-coach"
PORTABILITY_DENYLIST = (
    "/Users/",
    "intern" + "-journal",
    ".ai-harness",
    "explorations/_active",
    "explorations/own",
    ".claude/skills/shared",
)
TEXT_SUFFIXES = {".md", ".py", ".json", ".yaml", ".yml", ".toml", ".txt"}


def load_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"无效 JSON {path.relative_to(REPO_ROOT)}: {exc}") from exc


def validate_skill(errors: list[str]) -> None:
    required = (
        "SKILL.md",
        "agents/openai.yaml",
        "assets/problem-bank.json",
        "assets/attempt-template.md",
        "assets/debrief-template.json",
        "references/coach-protocol.md",
        "references/state-and-evidence.md",
        "scripts/coach.py",
    )
    for relative in required:
        if not (SKILL_ROOT / relative).is_file():
            errors.append(f"缺少 skill 文件: {relative}")

    skill_path = SKILL_ROOT / "SKILL.md"
    if not skill_path.is_file():
        return
    text = skill_path.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    if len(parts) != 3 or parts[0].strip():
        errors.append("SKILL.md 缺少合法 YAML frontmatter")
        return
    frontmatter = parts[1]
    if not re.search(r"(?m)^name:\s*algorithm-coach\s*$", frontmatter):
        errors.append("SKILL.md name 必须为 algorithm-coach")
    if not re.search(r"(?m)^description:\s*(?:\||\S)", frontmatter):
        errors.append("SKILL.md 缺少 description")

    metadata = SKILL_ROOT / "agents" / "openai.yaml"
    if metadata.is_file():
        metadata_text = metadata.read_text(encoding="utf-8")
        for key in ("display_name", "short_description", "default_prompt"):
            if not re.search(rf"(?m)^\s+{key}:\s*\S", metadata_text):
                errors.append(f"agents/openai.yaml 缺少 {key}")
        if "$algorithm-coach" not in metadata_text:
            errors.append("agents/openai.yaml default_prompt 必须引用 $algorithm-coach")


def validate_catalog(errors: list[str]) -> None:
    path = SKILL_ROOT / "assets" / "problem-bank.json"
    if not path.is_file():
        return
    value = load_json(path)
    if not isinstance(value, dict) or value.get("schema_version") != 1:
        errors.append("problem-bank.json schema_version 必须为 1")
        return
    problems = value.get("problems")
    if not isinstance(problems, list) or not problems:
        errors.append("problem-bank.json problems 必须是非空列表")
        return
    ids: set[str] = set()
    for problem in problems:
        if not isinstance(problem, dict):
            errors.append("problem-bank.json 含非对象题目")
            continue
        problem_id = problem.get("id")
        if not isinstance(problem_id, str) or not problem_id:
            errors.append("题目缺少稳定 id")
            continue
        if problem_id in ids:
            errors.append(f"重复 problem id: {problem_id}")
        ids.add(problem_id)
        if not problem.get("target_skills"):
            errors.append(f"{problem_id} 缺少 target_skills")
        source = problem.get("source")
        if source != {"kind": "original", "license": "MIT"}:
            errors.append(f"{problem_id} 必须声明原创 MIT 来源")
        if len(problem.get("hints", [])) != 5:
            errors.append(f"{problem_id} 必须恰有 5 级提示")
        case_names = [
            case.get("name")
            for key in ("public_cases", "hidden_cases")
            for case in problem.get(key, [])
            if isinstance(case, dict)
        ]
        if len(case_names) != len(set(case_names)):
            errors.append(f"{problem_id} 存在重复测试名")


def validate_manifests(errors: list[str]) -> None:
    for relative in (".codex-plugin/plugin.json", ".claude-plugin/plugin.json"):
        path = REPO_ROOT / relative
        if not path.is_file():
            errors.append(f"缺少插件清单: {relative}")
            continue
        value = load_json(path)
        if not isinstance(value, dict) or value.get("name") != "algorithm-coach":
            errors.append(f"{relative} name 必须为 algorithm-coach")
        if not re.fullmatch(r"\d+\.\d+\.\d+", str(value.get("version", ""))):
            errors.append(f"{relative} version 必须为 semver")
        if value.get("skills") != "./skills/":
            errors.append(f"{relative} skills 必须指向 ./skills/")
        if value.get("license") != "MIT":
            errors.append(f"{relative} license 必须为 MIT")
        if value.get("repository") != "https://github.com/estelledc/algorithm-coach":
            errors.append(f"{relative} repository 必须指向公开仓库")


def validate_open_source_contract(errors: list[str]) -> None:
    license_path = REPO_ROOT / "LICENSE"
    if not license_path.is_file():
        errors.append("缺少根目录 LICENSE")
    elif not license_path.read_text(encoding="utf-8").startswith("MIT License\n"):
        errors.append("LICENSE 必须使用标准 MIT 文本")

    readme_path = REPO_ROOT / "README.md"
    if not readme_path.is_file():
        errors.append("缺少 README.md")
    else:
        readme = readme_path.read_text(encoding="utf-8")
        for required in (
            "Prototype v0.1.0",
            "learning outcome pending",
            "https://github.com/estelledc/algorithm-coach",
            "MIT License",
        ):
            if required not in readme:
                errors.append(f"README.md 缺少公开发布声明: {required}")


def validate_portability(errors: list[str]) -> None:
    excluded_parts = {".git", ".coach", ".venv", ".pytest_cache", "__pycache__"}
    candidates = [REPO_ROOT / "Makefile"]
    candidates.extend(
        path
        for path in REPO_ROOT.rglob("*")
        if path.is_file()
        and path.resolve() != Path(__file__).resolve()
        and path.suffix in TEXT_SUFFIXES
        and not excluded_parts.intersection(path.parts)
    )
    for path in candidates:
        text = path.read_text(encoding="utf-8")
        for denied in PORTABILITY_DENYLIST:
            if denied in text:
                errors.append(f"不可移植字符串 {denied!r}: {path.relative_to(REPO_ROOT)}")


def main() -> int:
    errors: list[str] = []
    validate_skill(errors)
    validate_catalog(errors)
    validate_manifests(errors)
    validate_open_source_contract(errors)
    validate_portability(errors)
    if errors:
        for error in sorted(set(errors)):
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("仓库契约通过: skill + catalog + plugin manifests + portability")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
