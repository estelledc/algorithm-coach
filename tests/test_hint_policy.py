from __future__ import annotations

import pytest

from algorithm_coach.hint_policy import (
    next_hint_level,
    normalize_reflection,
    reflection_input_length,
)
from algorithm_coach.models import CoachError


VALID_REFLECTION = "这是一段足够长的新尝试，用于验证异常输入"


def session_with(*reflections: str) -> dict:
    return {
        "hints_revealed": len(reflections),
        "hint_history": [
            {"level": level, "reflection": reflection}
            for level, reflection in enumerate(reflections, start=1)
        ],
    }


def test_normalize_reflection_collapses_formatting_only() -> None:
    assert normalize_reflection("  ＦＩＮＤ\u3000  Repeated\tWork  ") == "find repeated work"


def test_length_is_measured_before_casefold_expansion() -> None:
    assert reflection_input_length("ß" * 10) == 10
    with pytest.raises(CoachError, match="至少 20"):
        next_hint_level(session_with(), "ß" * 10)


@pytest.mark.parametrize("format_character", ["\u200b", "\ufeff", "\u2060"])
def test_default_ignorable_format_character_does_not_bypass_duplicate_gate(
    format_character: str,
) -> None:
    prior = "I have a brute force loop and found repeated lookup"
    equivalent = prior.replace("brute", f"bru{format_character}te")

    with pytest.raises(CoachError, match="与此前不同"):
        next_hint_level(session_with(prior), equivalent)


def test_rejects_format_equivalent_prior_reflection() -> None:
    prior = "I HAVE a brute force loop and found repeated lookup"
    equivalent = "  ｉ　ｈａｖｅ   ａ brute force loop and found repeated lookup  "

    with pytest.raises(CoachError, match="与此前不同"):
        next_hint_level(session_with(prior), equivalent)


def test_rejects_legacy_history_with_normalized_duplicate_reflections() -> None:
    prior = "I HAVE a brute force loop and found repeated lookup"
    equivalent = "  ｉ　ｈａｖｅ   ａ brute force loop and found repeated lookup  "
    session = session_with(prior, equivalent)

    with pytest.raises(CoachError, match="hint_history 含规范化后重复"):
        next_hint_level(session, VALID_REFLECTION)


def test_five_distinct_reflections_are_required_to_reach_l5() -> None:
    reflections = [
        f"第 {index} 次新尝试：我根据当前失败结果重新检查了不变量 {index}"
        for index in range(1, 6)
    ]
    session = session_with()

    for expected_level, reflection in enumerate(reflections, start=1):
        assert next_hint_level(session, reflection) == expected_level
        session["hints_revealed"] = expected_level
        session["hint_history"].append(
            {"level": expected_level, "reflection": reflection}
        )

    assert session["hints_revealed"] == 5
    sixth_reflection = (
        "第六次新尝试：我继续重新检查了一个完全不同的边界条件"
    )
    with pytest.raises(CoachError, match="没有更高提示"):
        next_hint_level(session, sixth_reflection)


@pytest.mark.parametrize(
    ("malformed_session", "reflection", "message"),
    [
        (None, VALID_REFLECTION, "session 必须是对象"),
        ({}, VALID_REFLECTION, "hints_revealed"),
        ({"hints_revealed": None, "hint_history": []}, VALID_REFLECTION, "hints_revealed"),
        ({"hints_revealed": 0}, VALID_REFLECTION, "hint_history"),
        ({"hints_revealed": 0, "hint_history": None}, VALID_REFLECTION, "hint_history"),
        ({"hints_revealed": 1, "hint_history": [None]}, VALID_REFLECTION, "必须是对象"),
        ({"hints_revealed": 1, "hint_history": [{}]}, VALID_REFLECTION, ".level"),
        (
            {"hints_revealed": 1, "hint_history": [{"level": 1}]},
            VALID_REFLECTION,
            ".reflection",
        ),
        (
            {"hints_revealed": 1, "hint_history": [{"level": 1, "reflection": None}]},
            VALID_REFLECTION,
            ".reflection",
        ),
        (
            {"hints_revealed": 1, "hint_history": [{"level": 1, "reflection": 42}]},
            VALID_REFLECTION,
            ".reflection",
        ),
        ({"hints_revealed": 0, "hint_history": []}, None, "reflection 必须是字符串"),
        ({"hints_revealed": 0, "hint_history": []}, 42, "reflection 必须是字符串"),
    ],
)
def test_malformed_session_history_and_reflection_fail_with_coach_error(
    malformed_session: object,
    reflection: object,
    message: str,
) -> None:
    with pytest.raises(CoachError, match=message):
        next_hint_level(malformed_session, reflection)


def test_l5_overflow_precedes_reflection_validation() -> None:
    session = session_with(
        *[
            (
                f"第 {index} 次已经记录的足够长的有效新尝试，"
                "并补充了不同边界分析"
            )
            for index in range(1, 6)
        ]
    )

    with pytest.raises(CoachError, match="已到 L5"):
        next_hint_level(session, None)


def test_invalid_zero_width_history_cannot_count_toward_l5() -> None:
    valid = [
        (
            f"第 {index} 次已经记录的足够长的有效新尝试，"
            "并补充了不同边界分析"
        )
        for index in range(1, 5)
    ]
    session = session_with(*valid, "\u200b" * 20)

    with pytest.raises(CoachError, match=r"hint_history\[4\].*20"):
        next_hint_level(session, None)
