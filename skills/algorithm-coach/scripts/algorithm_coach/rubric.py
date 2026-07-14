from __future__ import annotations

import copy
import re
from datetime import date
from typing import Any

from .models import (
    CoachError,
    RUBRIC_FIELDS,
    STAGES,
    THINKING_NAMESPACES,
    default_profile,
    new_skill_state,
    stage_rank,
)
from .scheduler import days_since, update_review


PATTERN_DEFINITIONS = {
    "reasoning.missing_invariant": ("reasoning", "没有明确写出循环、窗口或状态不变量"),
    "reasoning.repairs_without_diagnosis": ("reasoning", "多次修改代码前没有先定位失败根因"),
    "verification.no_counterexample": ("verification", "没有在运行测试前主动构造反例或边界"),
    "communication.unstructured_explanation": ("communication", "解释缺少问题、机制、正确性和复杂度结构"),
    "metacognition.overconfidence": ("metacognition", "失败前置信度明显高于客观结果"),
}

PLACEHOLDER_MARKERS = ("请替换", "请写", "待填写")


def validate_evidence(evidence: dict[str, Any]) -> None:
    for key in ("confidence_before", "confidence_after"):
        value = evidence.get(key)
        if not isinstance(value, (int, float)) or not 0 <= value <= 1:
            raise CoachError(f"{key} 必须在 0.0-1.0")
    for key in ("full_solution_seen", "ai_code_inserted", "external_resource_used"):
        if not isinstance(evidence.get(key), bool):
            raise CoachError(f"{key} 必须是布尔值")
    tests = evidence.get("self_generated_tests")
    if not isinstance(tests, list) or not all(isinstance(item, str) for item in tests):
        raise CoachError("self_generated_tests 必须是字符串数组")
    scores = evidence.get("scores")
    if not isinstance(scores, dict) or set(scores) != set(RUBRIC_FIELDS):
        raise CoachError(f"scores 必须恰好包含: {', '.join(RUBRIC_FIELDS)}")
    for key, value in scores.items():
        if not isinstance(value, int) or not 0 <= value <= 4:
            raise CoachError(f"scores.{key} 必须是 0-4 整数")
    reflection = evidence.get("reflection")
    if not isinstance(reflection, dict):
        raise CoachError("reflection 必须是对象")
    for key in ("root_cause", "next_rule", "transfer_plan"):
        value = reflection.get(key)
        if not isinstance(value, str) or len(value.strip()) < 8:
            raise CoachError(f"reflection.{key} 至少写 8 个字符")


def has_real_self_test(evidence: dict[str, Any]) -> bool:
    tests = [item.strip() for item in evidence.get("self_generated_tests", [])]
    return any(item and not any(marker in item for marker in PLACEHOLDER_MARKERS) for item in tests)


def derive_quality(session: dict[str, Any], judge: dict[str, Any], evidence: dict[str, Any]) -> int:
    validate_evidence(evidence)
    if judge.get("timed_out") or judge.get("fatal"):
        quality = 0
    elif not judge.get("passed"):
        quality = 2 if judge.get("public_passed") else 1
    else:
        scores = evidence["scores"]
        reasoning = (
            scores["problem_framing"]
            + scores["brute_force"]
            + scores["invariant"]
            + scores["correctness_argument"]
            + scores["complexity"]
            + scores["edge_cases"]
        ) / 6
        quality = 3 + round(reasoning / 4 * 2)

    hint_level = int(session.get("hints_revealed", 0))
    full_solution_seen = bool(session.get("full_solution_seen")) or evidence["full_solution_seen"]
    if hint_level >= 3:
        quality = min(quality, 3)
    if hint_level >= 5 or full_solution_seen or evidence["ai_code_inserted"]:
        quality = min(quality, 2)
    elif evidence["external_resource_used"]:
        quality = min(quality, 3)
    if not has_real_self_test(evidence):
        quality = min(quality, 3)
    return max(0, min(5, quality))


def is_independent(session: dict[str, Any], judge: dict[str, Any], evidence: dict[str, Any]) -> bool:
    scores = evidence["scores"]
    return bool(
        judge.get("passed")
        and int(session.get("hints_revealed", 0)) <= 1
        and not session.get("full_solution_seen")
        and not evidence["full_solution_seen"]
        and not evidence["ai_code_inserted"]
        and not evidence["external_resource_used"]
        and has_real_self_test(evidence)
        and scores["invariant"] >= 3
        and scores["correctness_argument"] >= 3
        and scores["edge_cases"] >= 2
    )


def build_outcome(
    session: dict[str, Any],
    judge: dict[str, Any],
    evidence: dict[str, Any],
) -> dict[str, Any]:
    validate_evidence(evidence)
    quality = derive_quality(session, judge, evidence)
    return {
        "schema_version": 1,
        "attempt_id": session["attempt_id"],
        "problem_id": session["problem_id"],
        "problem_version": session["problem_version"],
        "difficulty": session["difficulty"],
        "novelty": session["novelty"],
        "target_skills": list(session["target_skills"]),
        "started_at": session["started_at"],
        "completed_at": judge["run_at"],
        "judge": {
            "passed": bool(judge.get("passed")),
            "public_passed": bool(judge.get("public_passed")),
            "hidden_passed": bool(judge.get("hidden_passed")),
            "timed_out": bool(judge.get("timed_out")),
            "repair_number": int(judge.get("repair_number", 1)),
            "solution_sha256": judge.get("solution_sha256"),
        },
        "assistance": {
            "max_hint_level": int(session.get("hints_revealed", 0)),
            "full_solution_seen": bool(session.get("full_solution_seen"))
            or evidence["full_solution_seen"],
            "ai_code_inserted": evidence["ai_code_inserted"],
            "external_resource_used": evidence["external_resource_used"],
        },
        "scores": copy.deepcopy(evidence["scores"]),
        "confidence_before": float(evidence["confidence_before"]),
        "confidence_after": float(evidence["confidence_after"]),
        "self_generated_tests": list(evidence["self_generated_tests"]),
        "reflection": copy.deepcopy(evidence["reflection"]),
        "quality": quality,
        "independent": is_independent(session, judge, evidence),
    }


def _max_stage(current: str, candidate: str) -> str:
    return STAGES[max(stage_rank(current), stage_rank(candidate))]


def _candidate_stage(state: dict[str, Any], outcome: dict[str, Any], delay: int) -> str:
    current = state["stage"]
    assistance = outcome["assistance"]
    if assistance["full_solution_seen"] or assistance["ai_code_inserted"]:
        return _max_stage(current, "exposed")
    if not outcome["judge"]["passed"]:
        return _max_stage(current, "exposed")
    if assistance["max_hint_level"] >= 3:
        return _max_stage(current, "scaffolded")
    if not outcome["independent"]:
        return _max_stage(current, "exposed")
    if stage_rank(current) >= stage_rank("independent") and delay >= 1:
        if outcome["novelty"] in {"near_transfer", "mixed", "far_transfer"}:
            return _max_stage(current, "transferable")
        return _max_stage(current, "retained")
    return _max_stage(current, "independent")


def _update_axis(axis: dict[str, Any], observation: float) -> None:
    count = int(axis.get("evidence_count", 0))
    old_score = float(axis.get("score", 0.0))
    new_score = (old_score * count + observation) / (count + 1)
    axis["score"] = round(new_score, 3)
    axis["evidence_count"] = count + 1


def _valid_pattern_id(pattern_id: str, namespace: str) -> bool:
    match = re.fullmatch(r"([a-z_]+)\.([a-z][a-z0-9_]*)", pattern_id)
    return bool(match and match.group(1) == namespace and namespace in THINKING_NAMESPACES)


def _apply_pattern(
    profile: dict[str, Any],
    pattern_id: str,
    observed: bool,
    improved: bool,
    attempt_id: str,
    completed_at: str,
) -> None:
    namespace, description = PATTERN_DEFINITIONS[pattern_id]
    if not _valid_pattern_id(pattern_id, namespace):
        raise CoachError(f"内置 pattern ID 无效: {pattern_id}")
    patterns = profile["thinking"]["patterns"]
    existing = patterns.get(pattern_id)
    if observed:
        if existing is None:
            patterns[pattern_id] = {
                "namespace": namespace,
                "polarity": "negative",
                "description": description,
                "first_seen": completed_at,
                "last_seen": completed_at,
                "times_seen": 1,
                "improved": False,
                "examples": [{"attempt_id": attempt_id, "at": completed_at}],
                "history": [],
            }
            return
        existing["times_seen"] = int(existing.get("times_seen", 0)) + 1
        existing["last_seen"] = completed_at
        examples = existing.setdefault("examples", [])
        examples.append({"attempt_id": attempt_id, "at": completed_at})
        existing["examples"] = examples[-5:]
        if existing.get("improved"):
            existing["improved"] = False
            existing.setdefault("history", []).append(
                {"event": "regressed", "attempt_id": attempt_id, "at": completed_at}
            )
        return
    if improved and existing is not None and not existing.get("improved"):
        existing["improved"] = True
        existing["improved_at"] = completed_at
        existing.setdefault("history", []).append(
            {"event": "improved", "attempt_id": attempt_id, "at": completed_at}
        )


def _update_thinking(profile: dict[str, Any], outcome: dict[str, Any]) -> None:
    scores = outcome["scores"]
    passed_value = 1.0 if outcome["judge"]["passed"] else 0.0
    observations = {
        "reasoning": (
            scores["brute_force"] + scores["invariant"] + scores["correctness_argument"]
        )
        / 12,
        "verification": (scores["edge_cases"] / 4 + passed_value) / 2,
        "communication": scores["communication"] / 4,
        "metacognition": 1
        - abs(float(outcome["confidence_before"]) - passed_value),
    }
    for namespace, observation in observations.items():
        _update_axis(profile["thinking"]["axes"][namespace], observation)

    root_cause = outcome["reflection"]["root_cause"].strip()
    signals = {
        "reasoning.missing_invariant": (
            scores["invariant"] <= 1,
            scores["invariant"] >= 3,
        ),
        "verification.no_counterexample": (
            scores["edge_cases"] <= 1 or not any(outcome["self_generated_tests"]),
            scores["edge_cases"] >= 3 and bool(outcome["self_generated_tests"]),
        ),
        "communication.unstructured_explanation": (
            scores["communication"] <= 1,
            scores["communication"] >= 3,
        ),
        "metacognition.overconfidence": (
            outcome["confidence_before"] >= 0.75 and not outcome["judge"]["passed"],
            abs(float(outcome["confidence_before"]) - passed_value) <= 0.25,
        ),
        "reasoning.repairs_without_diagnosis": (
            outcome["judge"]["repair_number"] >= 3 and len(root_cause) < 20,
            len(root_cause) >= 20,
        ),
    }
    for pattern_id, (observed, improved) in signals.items():
        _apply_pattern(
            profile,
            pattern_id,
            observed,
            improved,
            outcome["attempt_id"],
            outcome["completed_at"],
        )


def apply_outcome(profile: dict[str, Any], outcome: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(profile)
    completion_day = date.fromisoformat(outcome["completed_at"][:10])
    for skill_id in outcome["target_skills"]:
        state = result["knowledge"].setdefault(skill_id, new_skill_state())
        delay = days_since(state.get("last_attempt_at"), outcome["completed_at"])
        state["stage"] = _candidate_stage(state, outcome, delay)

        same_problem_attempts = state.get("attempted_problems", []).count(outcome["problem_id"])
        alpha = 0.18 if same_problem_attempts else 0.35
        observation = (0.05, 0.2, 0.35, 0.55, 0.75, 0.9)[outcome["quality"]]
        old_confidence = float(state.get("confidence", 0.2))
        state["confidence"] = round(old_confidence * (1 - alpha) + observation * alpha, 3)
        if outcome["independent"]:
            state["difficulty_frontier"] = max(
                int(state.get("difficulty_frontier", 0)), int(outcome["difficulty"])
            )
        state["unstable"] = not outcome["judge"]["passed"]
        state["last_attempt_at"] = outcome["completed_at"]
        evidence = state.setdefault("evidence", [])
        if outcome["attempt_id"] not in evidence:
            evidence.append(outcome["attempt_id"])
        state["evidence"] = evidence[-20:]
        attempted = state.setdefault("attempted_problems", [])
        attempted.append(outcome["problem_id"])
        state["attempted_problems"] = attempted[-20:]

        review_key = f"skill:{skill_id}"
        result["review_queue"][review_key] = update_review(
            result["review_queue"].get(review_key), outcome["quality"], completion_day
        )

    _update_thinking(result, outcome)
    result["history"].append(
        {
            "attempt_id": outcome["attempt_id"],
            "problem_id": outcome["problem_id"],
            "completed_at": outcome["completed_at"],
            "passed": outcome["judge"]["passed"],
            "quality": outcome["quality"],
            "independent": outcome["independent"],
        }
    )
    result["updated_at"] = outcome["completed_at"]
    return result


def rebuild_profile(outcomes: list[dict[str, Any]], active_attempt: str | None = None) -> dict[str, Any]:
    if outcomes:
        created_at = min(outcome["started_at"] for outcome in outcomes)
    else:
        created_at = None
    profile = default_profile(created_at)
    seen: set[str] = set()
    for outcome in sorted(outcomes, key=lambda item: (item["completed_at"], item["attempt_id"])):
        attempt_id = outcome.get("attempt_id")
        if not isinstance(attempt_id, str) or attempt_id in seen:
            raise CoachError(f"outcome attempt_id 缺失或重复: {attempt_id!r}")
        seen.add(attempt_id)
        profile = apply_outcome(profile, outcome)
    profile["active_attempt"] = active_attempt
    return profile
