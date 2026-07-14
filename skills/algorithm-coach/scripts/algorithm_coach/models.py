from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


STAGES = ("unseen", "exposed", "scaffolded", "independent", "retained", "transferable")
THINKING_NAMESPACES = ("reasoning", "verification", "communication", "metacognition")
RUBRIC_FIELDS = (
    "problem_framing",
    "brute_force",
    "invariant",
    "correctness_argument",
    "complexity",
    "edge_cases",
    "communication",
)


class CoachError(RuntimeError):
    """A user-actionable coach error."""


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def stage_rank(stage: str) -> int:
    try:
        return STAGES.index(stage)
    except ValueError as exc:
        raise CoachError(f"未知掌握阶段: {stage}") from exc


def default_profile(now: str | None = None) -> dict[str, Any]:
    timestamp = now or utc_now()
    return {
        "schema_version": 1,
        "created_at": timestamp,
        "updated_at": timestamp,
        "active_attempt": None,
        "knowledge": {},
        "thinking": {
            "axes": {
                namespace: {"score": 0.0, "evidence_count": 0}
                for namespace in THINKING_NAMESPACES
            },
            "patterns": {},
        },
        "review_queue": {},
        "history": [],
    }


def new_skill_state() -> dict[str, Any]:
    return {
        "stage": "unseen",
        "confidence": 0.2,
        "difficulty_frontier": 0,
        "evidence": [],
        "attempted_problems": [],
        "last_attempt_at": None,
        "unstable": False,
    }


def validate_profile(profile: dict[str, Any]) -> None:
    if profile.get("schema_version") != 1:
        raise CoachError("profile schema_version 必须为 1")
    if not isinstance(profile.get("knowledge"), dict):
        raise CoachError("profile.knowledge 必须是对象")
    thinking = profile.get("thinking")
    if not isinstance(thinking, dict):
        raise CoachError("profile.thinking 必须是对象")
    axes = thinking.get("axes")
    if not isinstance(axes, dict) or set(axes) != set(THINKING_NAMESPACES):
        raise CoachError("thinking.axes 必须保持四个固定 namespace")
    if not isinstance(thinking.get("patterns"), dict):
        raise CoachError("thinking.patterns 必须是对象")
    if not isinstance(profile.get("review_queue"), dict):
        raise CoachError("profile.review_queue 必须是对象")
    if not isinstance(profile.get("history"), list):
        raise CoachError("profile.history 必须是数组")
    for skill_id, state in profile["knowledge"].items():
        if not isinstance(skill_id, str) or not skill_id:
            raise CoachError("knowledge skill ID 不能为空")
        if not isinstance(state, dict):
            raise CoachError(f"knowledge.{skill_id} 必须是对象")
        stage_rank(state.get("stage", ""))
        confidence = state.get("confidence")
        if not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
            raise CoachError(f"knowledge.{skill_id}.confidence 必须在 0-1")
