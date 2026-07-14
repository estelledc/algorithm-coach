from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import CoachError, STAGES


def load_catalog(path: Path) -> list[dict[str, Any]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise CoachError(f"题库不存在: {path}") from exc
    except json.JSONDecodeError as exc:
        raise CoachError(f"题库 JSON 无效: {exc}") from exc
    if payload.get("schema_version") != 1 or not isinstance(payload.get("problems"), list):
        raise CoachError("题库 schema 无效")
    seen: set[str] = set()
    problems: list[dict[str, Any]] = []
    for raw in payload["problems"]:
        if not isinstance(raw, dict):
            raise CoachError("题库条目必须是对象")
        problem_id = raw.get("id")
        if not isinstance(problem_id, str) or not problem_id or problem_id in seen:
            raise CoachError(f"题目 ID 无效或重复: {problem_id!r}")
        seen.add(problem_id)
        if not raw.get("target_skills"):
            raise CoachError(f"题目 {problem_id} 缺少稳定 target_skills")
        if len(raw.get("hints", [])) != 5:
            raise CoachError(f"题目 {problem_id} 必须恰好有 5 级提示")
        for prerequisite in raw.get("prerequisites", []):
            if prerequisite.get("min_stage") not in STAGES:
                raise CoachError(f"题目 {problem_id} 的 prerequisite stage 无效")
        problems.append(raw)
    return problems


def get_problem(problems: list[dict[str, Any]], problem_id: str) -> dict[str, Any]:
    for problem in problems:
        if problem["id"] == problem_id:
            return problem
    raise CoachError(f"未知题目: {problem_id}")
