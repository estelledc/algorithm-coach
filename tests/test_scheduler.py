from __future__ import annotations

from datetime import date

from algorithm_coach.catalog import load_catalog
from algorithm_coach.models import default_profile, new_skill_state
from algorithm_coach.paths import default_catalog
from algorithm_coach.scheduler import select_next, update_review


def test_sm2_inspired_success_and_failure_intervals() -> None:
    today = date(2026, 7, 14)
    first = update_review(None, 5, today)
    assert first["interval_days"] == 1
    assert first["next_review"] == "2026-07-15"

    second = update_review(first, 5, date(2026, 7, 15))
    assert second["interval_days"] == 3
    assert second["next_review"] == "2026-07-18"

    failed = update_review(second, 1, date(2026, 7, 18))
    assert failed["repetitions"] == 0
    assert failed["interval_days"] == 1


def test_next_starts_with_unseen_baseline() -> None:
    problems = load_catalog(default_catalog())
    problem, reason = select_next(
        problems,
        default_profile("2026-07-14T00:00:00+00:00"),
        date(2026, 7, 14),
    )
    assert problem["novelty"] == "baseline"
    assert "未见题" in reason


def test_due_skill_prefers_unseen_transfer_variant() -> None:
    problems = load_catalog(default_catalog())
    profile = default_profile("2026-07-14T00:00:00+00:00")
    state = new_skill_state()
    state["stage"] = "independent"
    state["attempted_problems"] = ["pair-target-indices"]
    profile["knowledge"]["hash-map.lookup-complement"] = state
    profile["review_queue"]["skill:hash-map.lookup-complement"] = {
        "interval_days": 1,
        "ease_factor": 2.4,
        "repetitions": 1,
        "next_review": "2026-07-14",
        "last_quality": 4,
    }
    profile["history"].append({"problem_id": "pair-target-indices"})

    problem, reason = select_next(problems, profile, date(2026, 7, 14))
    assert problem["id"] == "pair-difference-indices"
    assert "已到期" in reason
