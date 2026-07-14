from __future__ import annotations

from copy import deepcopy

from algorithm_coach.models import default_profile
from algorithm_coach.rubric import apply_outcome, build_outcome, rebuild_profile


def session(**overrides):
    value = {
        "attempt_id": "a1",
        "problem_id": "pair-target-indices",
        "problem_version": 1,
        "difficulty": 1,
        "novelty": "baseline",
        "target_skills": ["hash-map.lookup-complement"],
        "started_at": "2026-07-14T01:00:00+00:00",
        "hints_revealed": 0,
        "full_solution_seen": False,
    }
    value.update(overrides)
    return value


def judge(passed: bool = True, **overrides):
    value = {
        "run_at": "2026-07-14T01:30:00+00:00",
        "passed": passed,
        "public_passed": passed,
        "hidden_passed": passed,
        "timed_out": False,
        "repair_number": 1,
        "solution_sha256": "abc",
    }
    value.update(overrides)
    return value


def evidence(score: int = 4, **overrides):
    value = {
        "confidence_before": 0.6,
        "confidence_after": 0.8,
        "full_solution_seen": False,
        "ai_code_inserted": False,
        "external_resource_used": False,
        "self_generated_tests": ["空列表与只有一个可行答案的位置"],
        "scores": {
            "problem_framing": score,
            "brute_force": score,
            "invariant": score,
            "correctness_argument": score,
            "complexity": score,
            "edge_cases": score,
            "communication": score,
        },
        "reflection": {
            "root_cause": "最容易忘记先查询补数再写入当前元素",
            "next_rule": "先写不变量再写循环",
            "transfer_plan": "隔天完成固定差值变式",
        },
    }
    value.update(overrides)
    return value


def test_independent_success_updates_stage_and_separate_frontier() -> None:
    outcome = build_outcome(session(), judge(), evidence())
    profile = apply_outcome(default_profile("2026-07-14T00:00:00+00:00"), outcome)
    state = profile["knowledge"]["hash-map.lookup-complement"]
    assert outcome["independent"] is True
    assert state["stage"] == "independent"
    assert state["difficulty_frontier"] == 1
    assert 0 < state["confidence"] < 1
    assert profile["review_queue"]["skill:hash-map.lookup-complement"]["next_review"] == "2026-07-15"


def test_full_solution_seen_caps_stage_at_exposed() -> None:
    assisted = evidence(full_solution_seen=True)
    outcome = build_outcome(
        session(hints_revealed=5, full_solution_seen=True),
        judge(),
        assisted,
    )
    profile = apply_outcome(default_profile("2026-07-14T00:00:00+00:00"), outcome)
    state = profile["knowledge"]["hash-map.lookup-complement"]
    assert outcome["quality"] <= 2
    assert outcome["independent"] is False
    assert state["stage"] == "exposed"
    assert state["difficulty_frontier"] == 0


def test_delayed_near_transfer_reaches_transferable() -> None:
    first = build_outcome(session(), judge(), evidence())
    profile = apply_outcome(default_profile("2026-07-14T00:00:00+00:00"), first)
    second_session = session(
        attempt_id="a2",
        problem_id="pair-difference-indices",
        novelty="near_transfer",
        difficulty=2,
        started_at="2026-07-16T01:00:00+00:00",
    )
    second_judge = judge(run_at="2026-07-16T01:30:00+00:00")
    second = build_outcome(second_session, second_judge, evidence())
    profile = apply_outcome(profile, second)
    state = profile["knowledge"]["hash-map.lookup-complement"]
    assert state["stage"] == "transferable"
    assert state["difficulty_frontier"] == 2


def test_behavior_pattern_add_improve_and_regress() -> None:
    weak = evidence(score=1, confidence_before=0.9)
    first = build_outcome(session(), judge(False), weak)
    profile = apply_outcome(default_profile("2026-07-14T00:00:00+00:00"), first)
    pattern = profile["thinking"]["patterns"]["reasoning.missing_invariant"]
    assert pattern["times_seen"] == 1
    assert pattern["improved"] is False

    strong_session = session(attempt_id="a2", started_at="2026-07-15T01:00:00+00:00")
    strong_judge = judge(run_at="2026-07-15T01:30:00+00:00")
    strong = build_outcome(strong_session, strong_judge, evidence())
    profile = apply_outcome(profile, strong)
    assert profile["thinking"]["patterns"]["reasoning.missing_invariant"]["improved"] is True

    weak_again_session = session(
        attempt_id="a3",
        started_at="2026-07-16T01:00:00+00:00",
    )
    weak_again_judge = judge(False, run_at="2026-07-16T01:30:00+00:00")
    weak_again = build_outcome(weak_again_session, weak_again_judge, weak)
    profile = apply_outcome(profile, weak_again)
    pattern = profile["thinking"]["patterns"]["reasoning.missing_invariant"]
    assert pattern["times_seen"] == 2
    assert pattern["improved"] is False
    assert pattern["history"][-1]["event"] == "regressed"


def test_rebuild_is_deterministic() -> None:
    first = build_outcome(session(), judge(), evidence())
    second_session = deepcopy(
        session(attempt_id="a2", started_at="2026-07-15T01:00:00+00:00")
    )
    second = build_outcome(
        second_session,
        judge(run_at="2026-07-15T01:30:00+00:00"),
        evidence(),
    )
    one = rebuild_profile([second, first])
    two = rebuild_profile([first, second])
    assert one == two
