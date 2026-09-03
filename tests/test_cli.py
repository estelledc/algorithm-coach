from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pytest

from algorithm_coach.cli import command_hint, main
from algorithm_coach.models import CoachError
from algorithm_coach.paths import default_catalog
from algorithm_coach.store import (
    CoachStore,
    TrustedAttemptDirectory,
    atomic_write_json,
)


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


def test_hint_rejects_format_equivalent_progress_without_mutation(tmp_path: Path) -> None:
    home = tmp_path / "coach"
    prefix = ["--home", str(home)]
    assert main([*prefix, "init"]) == 0
    assert main([*prefix, "start", "first-true-index"]) == 0

    profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    attempt_id = profile["active_attempt"]
    attempt_dir = home / "attempts" / attempt_id
    first = "I HAVE a brute force loop and found repeated lookup"
    equivalent = "  ｉ　ｈａｖｅ   ａ brute force loop and found repeated lookup  "

    assert main([*prefix, "hint", "--reflection", first]) == 0
    session_path = attempt_dir / "session.json"
    session_before = session_path.read_bytes()
    attempt_before = (attempt_dir / "attempt.md").read_bytes()

    assert main([*prefix, "hint", "--reflection", equivalent]) == 2
    assert session_path.read_bytes() == session_before
    assert (attempt_dir / "attempt.md").read_bytes() == attempt_before

    distinct = "I checked the loop boundary and wrote a different minimal counterexample"
    assert main([*prefix, "hint", "--reflection", distinct]) == 0
    session = json.loads(session_path.read_text(encoding="utf-8"))
    assert session["hints_revealed"] == 2
    assert len(session["hint_history"]) == 2


def test_hint_rejects_malformed_history_without_mutation(tmp_path: Path) -> None:
    home = tmp_path / "coach"
    prefix = ["--home", str(home)]
    assert main([*prefix, "init"]) == 0
    assert main([*prefix, "start", "first-true-index"]) == 0

    profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    attempt_dir = home / "attempts" / profile["active_attempt"]
    session_path = attempt_dir / "session.json"
    malformed = json.loads(session_path.read_text(encoding="utf-8"))
    malformed.pop("hint_history")
    session_path.write_text(json.dumps(malformed), encoding="utf-8")
    session_before = session_path.read_bytes()
    attempt_before = (attempt_dir / "attempt.md").read_bytes()

    reflection = "我重新检查了边界不变量并写出一个足够长的新反例"
    assert main([*prefix, "hint", "--reflection", reflection]) == 2
    assert session_path.read_bytes() == session_before
    assert (attempt_dir / "attempt.md").read_bytes() == attempt_before


def test_hint_rejects_legacy_duplicate_history_without_mutation(
    tmp_path: Path,
    capsys,
) -> None:
    home = tmp_path / "coach"
    prefix = ["--home", str(home)]
    assert main([*prefix, "init"]) == 0
    assert main([*prefix, "start", "first-true-index"]) == 0

    profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    attempt_dir = home / "attempts" / profile["active_attempt"]
    session_path = attempt_dir / "session.json"
    session = json.loads(session_path.read_text(encoding="utf-8"))
    session["hints_revealed"] = 2
    session["hint_history"] = [
        {
            "level": 1,
            "reflection": "I HAVE a brute force loop and found repeated lookup",
        },
        {
            "level": 2,
            "reflection": "  ｉ　ｈａｖｅ   ａ brute force loop and found repeated lookup  ",
        },
    ]
    session_path.write_text(json.dumps(session), encoding="utf-8")
    session_before = session_path.read_bytes()
    attempt_before = (attempt_dir / "attempt.md").read_bytes()
    capsys.readouterr()

    reflection = "I checked a new boundary and wrote a distinct minimal counterexample"
    assert main([*prefix, "hint", "--reflection", reflection]) == 2
    assert "hint_history 含规范化后重复" in capsys.readouterr().err
    assert session_path.read_bytes() == session_before
    assert (attempt_dir / "attempt.md").read_bytes() == attempt_before


@pytest.mark.parametrize(
    ("identity_case", "session_attempt_id"),
    [
        ("missing", None),
        ("non-string", 42),
        ("mismatch", "attempt-b"),
    ],
)
def test_hint_rejects_session_identity_errors_without_mutation(
    tmp_path: Path,
    capsys,
    identity_case: str,
    session_attempt_id: object,
) -> None:
    home = tmp_path / "coach"
    prefix = ["--home", str(home)]
    assert main([*prefix, "init"]) == 0
    assert main([*prefix, "start", "first-true-index"]) == 0

    profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    attempt_id = profile["active_attempt"]
    attempt_dir = home / "attempts" / attempt_id
    session_path = attempt_dir / "session.json"
    session = json.loads(session_path.read_text(encoding="utf-8"))
    if identity_case == "missing":
        session.pop("attempt_id")
    else:
        session["attempt_id"] = session_attempt_id
    session_path.write_text(json.dumps(session), encoding="utf-8")
    session_before = session_path.read_bytes()
    attempt_before = (attempt_dir / "attempt.md").read_bytes()
    capsys.readouterr()

    reflection = "I checked a new boundary and wrote a distinct minimal counterexample"
    result = main([*prefix, "hint", attempt_id, "--reflection", reflection])
    assert result == 2
    assert "session.attempt_id" in capsys.readouterr().err
    assert session_path.read_bytes() == session_before
    assert (attempt_dir / "attempt.md").read_bytes() == attempt_before


@pytest.mark.parametrize(
    ("problem_case", "problem_id", "expected_error"),
    [
        ("missing", None, "session.problem_id"),
        ("non-string", 42, "session.problem_id"),
        ("blank", "   ", "session.problem_id"),
        ("unknown", "not-in-catalog", "未知题目"),
    ],
)
def test_hint_rejects_problem_identity_errors_without_mutation(
    tmp_path: Path,
    capsys,
    problem_case: str,
    problem_id: object,
    expected_error: str,
) -> None:
    home = tmp_path / "coach"
    prefix = ["--home", str(home)]
    assert main([*prefix, "init"]) == 0
    assert main([*prefix, "start", "first-true-index"]) == 0

    profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    attempt_id = profile["active_attempt"]
    attempt_dir = home / "attempts" / attempt_id
    session_path = attempt_dir / "session.json"
    session = json.loads(session_path.read_text(encoding="utf-8"))
    if problem_case == "missing":
        session.pop("problem_id")
    else:
        session["problem_id"] = problem_id
    session_path.write_text(json.dumps(session), encoding="utf-8")
    session_before = session_path.read_bytes()
    attempt_before = (attempt_dir / "attempt.md").read_bytes()
    capsys.readouterr()

    reflection = "I checked a new boundary and wrote a distinct minimal counterexample"
    result = main([*prefix, "hint", attempt_id, "--reflection", reflection])
    assert result == 2
    assert expected_error in capsys.readouterr().err
    assert session_path.read_bytes() == session_before
    assert (attempt_dir / "attempt.md").read_bytes() == attempt_before


@pytest.mark.parametrize("reflection", [None, 42])
def test_command_hint_rejects_non_string_reflection_before_strip_without_mutation(
    tmp_path: Path,
    reflection: object,
) -> None:
    home = tmp_path / "coach"
    prefix = ["--home", str(home)]
    assert main([*prefix, "init"]) == 0
    assert main([*prefix, "start", "first-true-index"]) == 0

    profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    attempt_dir = home / "attempts" / profile["active_attempt"]
    session_path = attempt_dir / "session.json"
    session_before = session_path.read_bytes()
    attempt_before = (attempt_dir / "attempt.md").read_bytes()
    args = argparse.Namespace(
        home=str(home),
        catalog=str(default_catalog()),
        attempt_id=None,
        reflection=reflection,
    )

    with pytest.raises(CoachError, match="reflection 必须是字符串"):
        command_hint(args)
    assert session_path.read_bytes() == session_before
    assert (attempt_dir / "attempt.md").read_bytes() == attempt_before


def test_hint_replace_failure_restores_both_byte_exact_snapshots(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    home = tmp_path / "coach"
    prefix = ["--home", str(home)]
    assert main([*prefix, "init"]) == 0
    assert main([*prefix, "start", "first-true-index"]) == 0

    profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    attempt_dir = home / "attempts" / profile["active_attempt"]
    session_path = attempt_dir / "session.json"
    session = json.loads(session_path.read_text(encoding="utf-8"))
    noncanonical_session = json.dumps(
        session,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    session_path.write_bytes(noncanonical_session)
    session_before = session_path.read_bytes()
    attempt_before = (attempt_dir / "attempt.md").read_bytes()
    capsys.readouterr()

    original_replace = TrustedAttemptDirectory.replace_bytes
    injected = False

    def replace_then_fail_once(
        attempt: TrustedAttemptDirectory,
        filename: str,
        value: bytes,
    ) -> None:
        nonlocal injected
        original_replace(attempt, filename, value)
        if filename == "attempt.md" and not injected:
            injected = True
            raise OSError("injected failure after attempt replacement")

    monkeypatch.setattr(
        TrustedAttemptDirectory,
        "replace_bytes",
        replace_then_fail_once,
    )
    reflection = "我重新检查了边界不变量并写出一个足够长的新反例"
    assert main([*prefix, "hint", "--reflection", reflection]) == 2
    assert "两文件已恢复为原始字节" in capsys.readouterr().err
    assert session_path.read_bytes() == session_before
    assert (attempt_dir / "attempt.md").read_bytes() == attempt_before


def test_hint_rejects_attempt_symlink_without_touching_external_target(
    tmp_path: Path,
) -> None:
    home = tmp_path / "coach"
    prefix = ["--home", str(home)]
    assert main([*prefix, "init"]) == 0
    assert main([*prefix, "start", "first-true-index"]) == 0

    profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    attempt_dir = home / "attempts" / profile["active_attempt"]
    session_path = attempt_dir / "session.json"
    session_before = session_path.read_bytes()
    external = tmp_path / "outside-attempt.md"
    external.write_bytes(b"outside")
    attempt_path = attempt_dir / "attempt.md"
    attempt_path.unlink()
    attempt_path.symlink_to(external)

    reflection = "我重新检查了边界不变量并写出一个足够长的新反例"
    assert main([*prefix, "hint", "--reflection", reflection]) == 2
    assert session_path.read_bytes() == session_before
    assert attempt_path.is_symlink()
    assert external.read_bytes() == b"outside"


def test_hint_atomic_replace_does_not_modify_raced_external_hardlink(
    tmp_path: Path,
    monkeypatch,
) -> None:
    home = tmp_path / "coach"
    prefix = ["--home", str(home)]
    assert main([*prefix, "init"]) == 0
    assert main([*prefix, "start", "first-true-index"]) == 0

    profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    attempt_dir = home / "attempts" / profile["active_attempt"]
    attempt_path = attempt_dir / "attempt.md"
    external = tmp_path / "outside-hardlink-race.md"
    external.write_bytes(b"outside")
    original_replace = TrustedAttemptDirectory.replace_bytes
    injected = False

    def inject_hardlink_before_replace(
        attempt: TrustedAttemptDirectory,
        filename: str,
        value: bytes,
    ) -> None:
        nonlocal injected
        if filename == "attempt.md" and not injected:
            injected = True
            attempt_path.unlink()
            os.link(external, attempt_path)
        original_replace(attempt, filename, value)

    monkeypatch.setattr(
        TrustedAttemptDirectory,
        "replace_bytes",
        inject_hardlink_before_replace,
    )
    reflection = "我重新检查了边界不变量并写出一个足够长的新反例"
    assert main([*prefix, "hint", "--reflection", reflection]) == 0
    assert not attempt_path.is_symlink()
    assert external.read_bytes() == b"outside"
    assert reflection.encode("utf-8") in attempt_path.read_bytes()


def test_hint_directory_rebind_fails_without_following_new_symlink(
    tmp_path: Path,
    monkeypatch,
    capsys,
) -> None:
    home = tmp_path / "coach"
    prefix = ["--home", str(home)]
    assert main([*prefix, "init"]) == 0
    assert main([*prefix, "start", "first-true-index"]) == 0

    profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    attempt_id = profile["active_attempt"]
    attempt_dir = home / "attempts" / attempt_id
    moved_dir = home / "attempts" / f"{attempt_id}-moved"
    outside = tmp_path / "outside-directory-race"
    outside.mkdir()
    sentinel = outside / "attempt.md"
    sentinel.write_bytes(b"outside")
    original_replace = TrustedAttemptDirectory.replace_bytes
    injected = False

    def rebind_directory_before_attempt_replace(
        attempt: TrustedAttemptDirectory,
        filename: str,
        value: bytes,
    ) -> None:
        nonlocal injected
        if filename == "attempt.md" and not injected:
            injected = True
            attempt_dir.rename(moved_dir)
            attempt_dir.symlink_to(outside, target_is_directory=True)
        original_replace(attempt, filename, value)

    monkeypatch.setattr(
        TrustedAttemptDirectory,
        "replace_bytes",
        rebind_directory_before_attempt_replace,
    )
    reflection = "我重新检查了边界不变量并写出一个足够长的新反例"
    capsys.readouterr()
    assert main([*prefix, "hint", "--reflection", reflection]) == 2
    error = capsys.readouterr().err
    assert "未能完整回滚" in error
    assert "已恢复为原始字节" not in error
    assert attempt_dir.is_symlink()
    assert sentinel.read_bytes() == b"outside"
    assert reflection.encode("utf-8") not in (moved_dir / "attempt.md").read_bytes()


def test_atomic_write_json_closes_raw_fd_when_fdopen_fails(
    tmp_path: Path,
    monkeypatch,
) -> None:
    target = tmp_path / "target.json"
    target.write_bytes(b"original")
    captured_fds: list[int] = []

    def fail_fdopen(fd: int, *_args, **_kwargs):
        captured_fds.append(fd)
        raise OSError("injected fdopen failure")

    monkeypatch.setattr(os, "fdopen", fail_fdopen)
    with pytest.raises(OSError, match="fdopen failure"):
        atomic_write_json(target, {"replacement": True})

    assert target.read_bytes() == b"original"
    assert len(captured_fds) == 1
    with pytest.raises(OSError):
        os.fstat(captured_fds[0])
    assert list(tmp_path.glob(".target.json.*")) == []


def test_hint_l5_overflow_is_truthful_and_has_no_mutation(
    tmp_path: Path,
    capsys,
) -> None:
    home = tmp_path / "coach"
    prefix = ["--home", str(home)]
    assert main([*prefix, "init"]) == 0
    assert main([*prefix, "start", "first-true-index"]) == 0

    for index in range(1, 6):
        reflection = (
            f"第 {index} 次新尝试：我根据当前失败结果"
            f"重新检查了不变量 {index}"
        )
        assert main([*prefix, "hint", "--reflection", reflection]) == 0

    profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    attempt_dir = home / "attempts" / profile["active_attempt"]
    session_path = attempt_dir / "session.json"
    session_before = session_path.read_bytes()
    attempt_before = (attempt_dir / "attempt.md").read_bytes()
    capsys.readouterr()

    assert main([*prefix, "hint", "--reflection", "短"]) == 2
    captured = capsys.readouterr()
    assert "已到 L5" in captured.err
    assert "至少 20" not in captured.err
    assert session_path.read_bytes() == session_before
    assert (attempt_dir / "attempt.md").read_bytes() == attempt_before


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


def test_start_scaffolds_decisive_reasoning(tmp_path: Path, capsys) -> None:
    home = tmp_path / "coach"
    prefix = ["--home", str(home)]

    assert main([*prefix, "start", "first-true-index"]) == 0

    output = capsys.readouterr().out
    profile = json.loads((home / "profile.json").read_text(encoding="utf-8"))
    attempt_path = home / "attempts" / profile["active_attempt"] / "attempt.md"
    attempt = attempt_path.read_text(encoding="utf-8")

    assert "题意复述" not in output
    assert "暴力解" not in output
    assert "第一个会改变解法的决策" in output
    assert "核心不变量" in output
    assert "## 1. 核心判断" in attempt
    assert "## 2. 核心不变量 / 状态定义" in attempt
    assert "## 3. 方案取舍与复杂度" in attempt
    assert "用自己的话复述" not in attempt
    assert "暴力解" not in attempt
