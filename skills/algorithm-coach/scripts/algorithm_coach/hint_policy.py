from __future__ import annotations

import unicodedata
from typing import Any

from .models import CoachError


MIN_REFLECTION_LENGTH = 20
MAX_HINT_LEVEL = 5
IGNORABLE_FORMAT_CHARACTERS = frozenset({"\u200b", "\ufeff", "\u2060"})


def _require_reflection(reflection: object, field: str) -> str:
    if not isinstance(reflection, str):
        raise CoachError(f"{field} 必须是字符串")
    return reflection


def _without_ignorable_format_characters(reflection: str) -> str:
    return "".join(
        character
        for character in reflection
        if character not in IGNORABLE_FORMAT_CHARACTERS
    )


def _collapse_input_whitespace(reflection: str) -> str:
    return " ".join(reflection.strip().split())


def reflection_input_length(reflection: object) -> int:
    """Count input code points before NFKC/casefold expansion."""
    value = _require_reflection(reflection, "reflection")
    visible_input = _without_ignorable_format_characters(value)
    return len(_collapse_input_whitespace(visible_input))


def normalize_reflection(reflection: object) -> str:
    """Normalize an explicit formatting subset without guessing semantics."""
    value = _require_reflection(reflection, "reflection")
    value = _without_ignorable_format_characters(value)
    normalized = unicodedata.normalize("NFKC", value)
    return _collapse_input_whitespace(normalized).casefold()


def _validated_history(session: object) -> tuple[int, list[dict[str, Any]]]:
    if not isinstance(session, dict):
        raise CoachError("session 必须是对象")

    hints_revealed = session.get("hints_revealed")
    if (
        not isinstance(hints_revealed, int)
        or isinstance(hints_revealed, bool)
        or not 0 <= hints_revealed <= MAX_HINT_LEVEL
    ):
        raise CoachError("session.hints_revealed 必须是 0-5 整数")

    history = session.get("hint_history")
    if not isinstance(history, list):
        raise CoachError("session.hint_history 必须是数组")
    if len(history) != hints_revealed:
        raise CoachError("session.hint_history 与 hints_revealed 不一致")

    validated: list[dict[str, Any]] = []
    normalized_reflections: set[str] = set()
    for index, item in enumerate(history, start=1):
        if not isinstance(item, dict):
            raise CoachError(f"session.hint_history[{index - 1}] 必须是对象")
        level = item.get("level")
        if not isinstance(level, int) or isinstance(level, bool) or level != index:
            raise CoachError(f"session.hint_history[{index - 1}].level 必须是 {index}")
        reflection = _require_reflection(
            item.get("reflection"),
            f"session.hint_history[{index - 1}].reflection",
        )
        if reflection_input_length(reflection) < MIN_REFLECTION_LENGTH:
            raise CoachError(
                f"session.hint_history[{index - 1}].reflection 必须至少 20 个字符"
            )
        normalized = normalize_reflection(reflection)
        if normalized in normalized_reflections:
            raise CoachError("session.hint_history 含规范化后重复的 reflection")
        normalized_reflections.add(normalized)
        validated.append(item)
    return hints_revealed, validated


def next_hint_level(session: object, reflection: object) -> int:
    """Return the next level only when reflection contains distinct new progress."""
    hints_revealed, history = _validated_history(session)
    level = hints_revealed + 1
    if level > MAX_HINT_LEVEL:
        raise CoachError("已到 L5，没有更高提示；请实现、测试并复盘")

    if reflection_input_length(reflection) < MIN_REFLECTION_LENGTH:
        raise CoachError("下一提示前必须提交至少 20 个字符的新尝试")

    normalized = normalize_reflection(reflection)
    if any(
        normalize_reflection(item["reflection"]) == normalized
        for item in history
    ):
        raise CoachError("下一提示前必须提交与此前不同的新尝试")
    return level
