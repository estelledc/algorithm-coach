from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from .models import CoachError, new_skill_state, stage_rank


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise CoachError(f"日期无效: {value!r}") from exc


def default_review(today: date) -> dict[str, Any]:
    return {
        "interval_days": 0,
        "ease_factor": 2.5,
        "repetitions": 0,
        "next_review": today.isoformat(),
        "last_quality": None,
    }


def update_review(current: dict[str, Any] | None, quality: int, today: date) -> dict[str, Any]:
    if quality < 0 or quality > 5:
        raise CoachError("review quality 必须在 0-5")
    state = dict(current or default_review(today))
    repetitions = int(state.get("repetitions", 0))
    ease = float(state.get("ease_factor", 2.5))
    if quality >= 3:
        repetitions += 1
        if repetitions == 1:
            interval = 1
        elif repetitions == 2:
            interval = 3
        else:
            interval = max(1, round(float(state.get("interval_days", 1)) * ease))
    else:
        repetitions = 0
        interval = 1
    ease = max(1.3, ease + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)))
    return {
        "interval_days": interval,
        "ease_factor": round(ease, 2),
        "repetitions": repetitions,
        "next_review": (today + timedelta(days=interval)).isoformat(),
        "last_quality": quality,
    }


def prerequisites_met(problem: dict[str, Any], profile: dict[str, Any]) -> bool:
    knowledge = profile.get("knowledge", {})
    for prerequisite in problem.get("prerequisites", []):
        state = knowledge.get(prerequisite["skill"], new_skill_state())
        if stage_rank(state["stage"]) < stage_rank(prerequisite["min_stage"]):
            return False
    return True


def _history_problem_ids(profile: dict[str, Any]) -> list[str]:
    return [
        entry.get("problem_id", "")
        for entry in profile.get("history", [])
        if isinstance(entry, dict)
    ]


def due_skill_ids(profile: dict[str, Any], today: date) -> list[str]:
    due: list[tuple[str, str, float]] = []
    for key, review in profile.get("review_queue", {}).items():
        if not key.startswith("skill:") or not isinstance(review, dict):
            continue
        next_review = review.get("next_review", "9999-12-31")
        if _parse_date(next_review) <= today:
            due.append((key.removeprefix("skill:"), next_review, float(review.get("ease_factor", 2.5))))
    due.sort(key=lambda item: (item[1], item[2], item[0]))
    return [item[0] for item in due]


def select_next(
    problems: list[dict[str, Any]],
    profile: dict[str, Any],
    today: date | None = None,
) -> tuple[dict[str, Any], str]:
    if profile.get("active_attempt"):
        raise CoachError(f"已有活跃 attempt: {profile['active_attempt']}")
    current_day = today or date.today()
    history = _history_problem_ids(profile)
    attempted = set(history)

    for skill_id in due_skill_ids(profile, current_day):
        candidates = [
            problem
            for problem in problems
            if skill_id in problem["target_skills"] and prerequisites_met(problem, profile)
        ]
        if candidates:
            candidates.sort(
                key=lambda problem: (
                    problem["id"] in attempted,
                    history.count(problem["id"]),
                    0 if problem.get("novelty") != "baseline" else 1,
                    problem["difficulty"],
                    problem["id"],
                )
            )
            return candidates[0], f"技能 {skill_id} 已到期，优先用未见或较少见变式复习"

    eligible_unseen = [
        problem
        for problem in problems
        if problem["id"] not in attempted and prerequisites_met(problem, profile)
    ]
    if eligible_unseen:
        eligible_unseen.sort(
            key=lambda problem: (
                problem["difficulty"],
                0 if problem.get("novelty") == "baseline" else 1,
                problem["id"],
            )
        )
        return eligible_unseen[0], "当前没有到期技能，选择满足先修条件的未见题"

    if not problems:
        raise CoachError("题库为空")
    fallback = sorted(
        problems,
        key=lambda problem: (
            history.count(problem["id"]),
            problem["difficulty"],
            problem["id"],
        ),
    )[0]
    return fallback, "当前没有未见且满足先修的题，选择重复次数最少的巩固题"


def days_since(previous_iso: str | None, current_iso: str) -> int:
    if not previous_iso:
        return 0
    try:
        previous = datetime.fromisoformat(previous_iso).date()
        current = datetime.fromisoformat(current_iso).date()
    except ValueError:
        return 0
    return max(0, (current - previous).days)
