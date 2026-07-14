from __future__ import annotations

import json
from pathlib import Path

from algorithm_coach.cli import main


def test_end_to_end_cli_and_idempotent_debrief(tmp_path: Path) -> None:
    home = tmp_path / "coach"
    prefix = ["--home", str(home)]
    assert main([*prefix, "init"]) == 0
    assert main([*prefix, "start", "pair-target-indices"]) == 0

    profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    attempt_id = profile["active_attempt"]
    attempt_dir = home / "attempts" / attempt_id

    assert (
        main(
            [
                *prefix,
                "hint",
                attempt_id,
                "--reflection",
                "我先写了双层循环，发现重复查找补数导致平方复杂度",
            ]
        )
        == 0
    )
    (attempt_dir / "solution.py").write_text(
        "def solve(nums, target):\n"
        "    seen = {}\n"
        "    for i, value in enumerate(nums):\n"
        "        if target - value in seen:\n"
        "            return [seen[target - value], i]\n"
        "        seen[value] = i\n",
        encoding="utf-8",
    )
    assert main([*prefix, "submit", attempt_id]) == 0

    evidence_path = attempt_dir / "debrief.example.json"
    evidence_value = json.loads(evidence_path.read_text(encoding="utf-8"))
    evidence_value["self_generated_tests"] = ["补数等于当前值时不能重复使用同一下标"]
    evidence_value["scores"] = {key: 4 for key in evidence_value["scores"]}
    evidence_value["reflection"] = {
        "root_cause": "要先查询补数再写入当前值，避免重复使用当前元素",
        "next_rule": "先写不变量再开始编码",
        "transfer_plan": "隔天练习固定差值变式",
    }
    evidence_path.write_text(
        json.dumps(evidence_value, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    assert main([*prefix, "debrief", attempt_id, "--evidence", str(evidence_path)]) == 0
    assert main([*prefix, "debrief", attempt_id, "--evidence", str(evidence_path)]) == 0
    profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    assert len(profile["history"]) == 1
    assert profile["active_attempt"] is None
    assert main([*prefix, "rebuild"]) == 0
    assert main([*prefix, "validate"]) == 0


def test_hint_rejects_empty_progress(tmp_path: Path) -> None:
    home = tmp_path / "coach"
    prefix = ["--home", str(home)]
    assert main([*prefix, "init"]) == 0
    assert main([*prefix, "start", "first-true-index"]) == 0
    assert main([*prefix, "hint", "--reflection", "我不会"]) == 2


def test_existing_outcome_repairs_partial_debrief_state(tmp_path: Path) -> None:
    home = tmp_path / "coach"
    prefix = ["--home", str(home)]
    assert main([*prefix, "init"]) == 0
    assert main([*prefix, "start", "pair-target-indices"]) == 0
    profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    attempt_id = profile["active_attempt"]
    attempt_dir = home / "attempts" / attempt_id
    session = json.loads((attempt_dir / "session.json").read_text(encoding="utf-8"))
    outcome = {
        "schema_version": 1,
        "attempt_id": attempt_id,
        "problem_id": "pair-target-indices",
        "problem_version": 1,
        "difficulty": 1,
        "novelty": "baseline",
        "target_skills": ["hash-map.lookup-complement"],
        "started_at": session["started_at"],
        "completed_at": "2026-07-14T02:00:00+00:00",
        "judge": {
            "passed": False,
            "public_passed": False,
            "hidden_passed": False,
            "timed_out": False,
            "repair_number": 1,
            "solution_sha256": "partial",
        },
        "assistance": {
            "max_hint_level": 0,
            "full_solution_seen": False,
            "ai_code_inserted": False,
            "external_resource_used": False,
        },
        "scores": {
            "problem_framing": 1,
            "brute_force": 1,
            "invariant": 1,
            "correctness_argument": 1,
            "complexity": 1,
            "edge_cases": 1,
            "communication": 1,
        },
        "confidence_before": 0.5,
        "confidence_after": 0.3,
        "self_generated_tests": ["空输入边界"],
        "reflection": {
            "root_cause": "边界判断错误导致结果不完整",
            "next_rule": "先手算最小反例再改代码",
            "transfer_plan": "隔天重新闭卷完成同技能变式",
        },
        "quality": 1,
        "independent": False,
    }
    (attempt_dir / "outcome.json").write_text(
        json.dumps(outcome, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    assert (
        main(
            [
                *prefix,
                "debrief",
                attempt_id,
                "--evidence",
                str(attempt_dir / "debrief.example.json"),
            ]
        )
        == 0
    )
    repaired_session = json.loads((attempt_dir / "session.json").read_text(encoding="utf-8"))
    repaired_profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    assert repaired_session["status"] == "completed"
    assert repaired_profile["active_attempt"] is None
    assert len(repaired_profile["history"]) == 1
