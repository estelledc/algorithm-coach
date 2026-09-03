from __future__ import annotations

import argparse
import copy
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Sequence

from .catalog import get_problem, load_catalog
from .hint_policy import next_hint_level
from .judge import run_judge
from .models import CoachError, STAGES, utc_now, validate_profile
from .paths import default_catalog, default_home
from .rubric import build_outcome, rebuild_profile
from .scheduler import due_skill_ids, select_next
from .store import CoachStore, atomic_write_json, json_bytes, read_json, read_json_bytes


def _store_and_catalog(args: argparse.Namespace) -> tuple[CoachStore, list[dict[str, Any]]]:
    store = CoachStore(Path(args.home))
    store.initialize()
    return store, load_catalog(Path(args.catalog))


def _attempt_id(args: argparse.Namespace, store: CoachStore) -> str:
    explicit = getattr(args, "attempt_id", None)
    if explicit:
        return explicit
    profile = store.load_profile()
    active = profile.get("active_attempt")
    if not active:
        raise CoachError("没有活跃 attempt，请显式提供 attempt-id 或先 start")
    return active


def _load_outcomes(store: CoachStore) -> list[dict[str, Any]]:
    return [read_json(path) for path in store.outcome_paths()]


def _rebuild_and_save(store: CoachStore) -> dict[str, Any]:
    active_sessions = store.active_sessions()
    if len(active_sessions) > 1:
        raise CoachError("发现多个 active session，拒绝猜测主线")
    active = active_sessions[0]["attempt_id"] if active_sessions else None
    profile = rebuild_profile(_load_outcomes(store), active)
    store.save_profile(profile)
    return profile


def command_init(args: argparse.Namespace) -> int:
    store = CoachStore(Path(args.home))
    created = store.initialize()
    print(("已初始化" if created else "已存在") + f": {store.home}")
    return 0


def command_next(args: argparse.Namespace) -> int:
    store, problems = _store_and_catalog(args)
    problem, reason = select_next(problems, store.load_profile())
    print(f"下一题: {problem['id']} — {problem['title']}")
    print(f"难度: {problem['difficulty']} / 5")
    print(f"原因: {reason}")
    print("说明: 开题前不展示模式标签。")
    return 0


def command_start(args: argparse.Namespace) -> int:
    store, problems = _store_and_catalog(args)
    if args.problem_id:
        problem = get_problem(problems, args.problem_id)
    else:
        problem, _ = select_next(problems, store.load_profile())
    session, directory = store.create_attempt(problem)
    print(f"已开始: {session['attempt_id']} — {session['title']}")
    print(f"思考记录: {directory / 'attempt.md'}")
    print(f"代码: {directory / 'solution.py'}")
    print("从第一个会改变解法的决策开始：记录核心不变量、关键取舍或反例之一；不要先看题库标签。")
    return 0


def command_active(args: argparse.Namespace) -> int:
    store, _ = _store_and_catalog(args)
    profile = store.load_profile()
    active = profile.get("active_attempt")
    if not active:
        print("当前没有活跃 attempt。")
        return 0
    session = store.load_session(active)
    directory = store.attempt_dir(active)
    print(f"活跃: {active} — {session['title']}")
    print(f"提示等级: L{session['hints_revealed']} / 提交次数: {len(session['submissions'])}")
    print(f"思考记录: {directory / 'attempt.md'}")
    print(f"代码: {directory / 'solution.py'}")
    return 0


def command_hint(args: argparse.Namespace) -> int:
    store, problems = _store_and_catalog(args)
    attempt_id = _attempt_id(args, store)
    if not isinstance(attempt_id, str) or not attempt_id:
        raise CoachError("请求 attempt ID 必须是非空字符串")
    with store.open_trusted_attempt(attempt_id) as attempt:
        session_snapshot = attempt.read_bytes("session.json")
        session = read_json_bytes(session_snapshot, "session.json")
        session_attempt_id = session.get("attempt_id")
        if not isinstance(session_attempt_id, str) or not session_attempt_id:
            raise CoachError("session.attempt_id 必须是非空字符串")
        if session_attempt_id != attempt_id:
            raise CoachError("session.attempt_id 与请求 attempt ID 不一致")
        if session.get("status") != "active":
            raise CoachError("只能给 active attempt 解锁提示")
        problem_id = session.get("problem_id")
        if not isinstance(problem_id, str) or not problem_id.strip():
            raise CoachError("session.problem_id 必须是非空字符串")

        raw_reflection = getattr(args, "reflection", None)
        next_level = next_hint_level(session, raw_reflection)
        problem = get_problem(problems, problem_id)
        reflection = raw_reflection.strip()
        timestamp = utc_now()
        attempt_snapshot = attempt.read_bytes("attempt.md")

        updated_session = copy.deepcopy(session)
        updated_session["hints_revealed"] = next_level
        updated_session["hint_history"].append(
            {"level": next_level, "at": timestamp, "reflection": reflection}
        )
        if next_level == 5:
            updated_session["full_solution_seen"] = True
        record = f"\n- {timestamp} / L{next_level} 前：{reflection}\n".encode("utf-8")

        try:
            attempt.replace_bytes("session.json", json_bytes(updated_session))
            attempt.replace_bytes("attempt.md", attempt_snapshot + record)
            attempt.verify_binding()
        except Exception as exc:
            try:
                attempt.verify_binding()
                attempt.replace_bytes("session.json", session_snapshot)
                attempt.replace_bytes("attempt.md", attempt_snapshot)
                attempt.verify_binding()
            except Exception as rollback_exc:
                raise CoachError(
                    "提示记录写入失败，未能完整回滚两个原始文件"
                ) from rollback_exc
            raise CoachError(
                "提示记录写入失败，两文件已恢复为原始字节"
            ) from exc
    print(f"L{next_level}: {problem['hints'][next_level - 1]}")
    if next_level == 5:
        print("本次已标记完整思路暴露，不能提升为独立掌握。")
    return 0


def command_submit(args: argparse.Namespace) -> int:
    store, problems = _store_and_catalog(args)
    attempt_id = _attempt_id(args, store)
    session = store.load_session(attempt_id)
    if session.get("status") != "active":
        raise CoachError("只能提交 active attempt")
    problem = get_problem(problems, session["problem_id"])
    solution = Path(args.solution).expanduser().resolve() if args.solution else store.attempt_dir(attempt_id) / "solution.py"
    repair_number = len(session.get("submissions", [])) + 1
    result = run_judge(problem, solution, repair_number, timeout_seconds=args.timeout)
    judge_path = store.next_judge_path(attempt_id)
    atomic_write_json(judge_path, result)
    session["submissions"].append(judge_path.name)
    store.save_session(session)
    print(f"提交 #{repair_number}: {'通过' if result['passed'] else '未通过'}")
    print(f"公开测试: {'通过' if result['public_passed'] else '失败'}")
    print(f"过程隐藏测试: {'通过' if result['hidden_passed'] else '失败'}")
    if result.get("fatal"):
        print(f"运行错误: {result['fatal']}")
    for case in result.get("cases", []):
        if case["passed"]:
            continue
        if case["visibility"] == "public":
            print(
                f"- public/{case['name']}: actual={case.get('actual')!r}, "
                f"expected={case.get('expected')!r}, error={case.get('error')!r}"
            )
        else:
            print(f"- hidden/{case['name']}: 失败，error={case.get('error')!r}")
    print(f"事实记录: {judge_path}")
    return 0 if result["passed"] else 1


def command_debrief(args: argparse.Namespace) -> int:
    store, _ = _store_and_catalog(args)
    attempt_id = _attempt_id(args, store)
    directory = store.attempt_dir(attempt_id)
    outcome_path = directory / "outcome.json"
    if outcome_path.exists():
        outcome = read_json(outcome_path)
        session = store.load_session(attempt_id)
        if session.get("status") == "active":
            session["status"] = "completed"
            session["completed_at"] = outcome["completed_at"]
            store.save_session(session)
        _rebuild_and_save(store)
        print(
            f"已完成，未重复累计: {attempt_id} / quality={outcome['quality']} / "
            f"independent={outcome['independent']}"
        )
        return 0
    session = store.load_session(attempt_id)
    if session.get("status") != "active":
        raise CoachError("只能完成 active attempt")
    judge = read_json(store.latest_judge_path(attempt_id))
    evidence = read_json(Path(args.evidence).expanduser().resolve())
    outcome = build_outcome(session, judge, evidence)

    evidence_path = directory / "evidence.json"
    atomic_write_json(evidence_path, evidence)
    atomic_write_json(outcome_path, outcome)
    session["status"] = "completed"
    session["completed_at"] = outcome["completed_at"]
    store.save_session(session)
    profile = _rebuild_and_save(store)

    stages = [profile["knowledge"][skill]["stage"] for skill in outcome["target_skills"]]
    print(
        f"已完成: {attempt_id} / quality={outcome['quality']} / "
        f"independent={outcome['independent']}"
    )
    print(f"技能阶段: {', '.join(stages)}")
    print(f"不可变结果: {outcome_path}")
    return 0


def command_abandon(args: argparse.Namespace) -> int:
    store, _ = _store_and_catalog(args)
    attempt_id = _attempt_id(args, store)
    reason = args.reason.strip()
    if len(reason) < 5:
        raise CoachError("abandon reason 至少 5 个字符")
    session = store.load_session(attempt_id)
    if session.get("status") != "active":
        raise CoachError("只能放弃 active attempt")
    session["status"] = "abandoned"
    session["abandoned_at"] = utc_now()
    session["abandon_reason"] = reason
    store.save_session(session)
    atomic_write_json(
        store.attempt_dir(attempt_id) / "abandoned.json",
        {"attempt_id": attempt_id, "at": session["abandoned_at"], "reason": reason},
    )
    _rebuild_and_save(store)
    print(f"已放弃但保留证据: {attempt_id}")
    return 0


def command_status(args: argparse.Namespace) -> int:
    store, _ = _store_and_catalog(args)
    profile = store.load_profile()
    print(f"完成 attempts: {len(profile['history'])}")
    print(f"活跃 attempt: {profile.get('active_attempt') or '无'}")
    if not profile["knowledge"]:
        print("尚无掌握证据。")
        return 0
    for skill_id, state in sorted(profile["knowledge"].items()):
        unstable = " / unstable" if state.get("unstable") else ""
        print(
            f"- {skill_id}: {state['stage']}{unstable}; "
            f"调度置信度={state['confidence']:.2f}; "
            f"难度边界={state['difficulty_frontier']}; 证据={len(state['evidence'])}"
        )
    active_patterns = [
        pattern_id
        for pattern_id, pattern in profile["thinking"]["patterns"].items()
        if not pattern.get("improved")
    ]
    if active_patterns:
        print("待改善思维模式:")
        for pattern_id in sorted(active_patterns):
            pattern = profile["thinking"]["patterns"][pattern_id]
            print(f"- {pattern_id}: {pattern['description']}（{pattern['times_seen']} 次）")
    return 0


def command_due(args: argparse.Namespace) -> int:
    store, _ = _store_and_catalog(args)
    profile = store.load_profile()
    due = due_skill_ids(profile, date.today())
    if not due:
        print("今天没有到期技能。")
        return 0
    print("今天到期:")
    for skill_id in due:
        review = profile["review_queue"][f"skill:{skill_id}"]
        print(
            f"- {skill_id}: due={review['next_review']}, "
            f"interval={review['interval_days']}d, ease={review['ease_factor']}"
        )
    return 0


def command_rebuild(args: argparse.Namespace) -> int:
    store, _ = _store_and_catalog(args)
    profile = _rebuild_and_save(store)
    print(f"已从 {len(profile['history'])} 个 outcome 重建 profile: {store.profile_path}")
    return 0


def command_validate(args: argparse.Namespace) -> int:
    store, problems = _store_and_catalog(args)
    profile = store.load_profile()
    validate_profile(profile)
    problem_ids = {problem["id"] for problem in problems}
    seen: set[str] = set()
    for path in store.outcome_paths():
        outcome = read_json(path)
        attempt_id = outcome.get("attempt_id")
        if attempt_id in seen:
            raise CoachError(f"重复 outcome: {attempt_id}")
        seen.add(attempt_id)
        if outcome.get("problem_id") not in problem_ids:
            raise CoachError(f"outcome 引用未知题目: {outcome.get('problem_id')}")
        if not (store.attempt_dir(attempt_id) / "attempt.md").is_file():
            raise CoachError(f"outcome 缺少 attempt.md: {attempt_id}")
    print(f"验证通过: {len(problems)} 道题 / {len(seen)} 个 outcome / profile schema=1")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="本地、证据驱动的算法面试教练")
    parser.add_argument(
        "--home",
        default=None,
        help="运行态目录；默认使用 ALGORITHM_COACH_HOME 或系统用户数据目录",
    )
    parser.add_argument("--catalog", default=str(default_catalog()), help="题库 JSON")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init", help="初始化本地状态").set_defaults(handler=command_init)
    subparsers.add_parser("next", help="选择下一题").set_defaults(handler=command_next)

    start = subparsers.add_parser("start", help="开始一个 attempt")
    start.add_argument("problem_id", nargs="?")
    start.set_defaults(handler=command_start)

    subparsers.add_parser("active", help="查看活跃 attempt").set_defaults(handler=command_active)

    hint = subparsers.add_parser("hint", help="提交新尝试后解锁下一级提示")
    hint.add_argument("attempt_id", nargs="?")
    hint.add_argument("--reflection", required=True)
    hint.set_defaults(handler=command_hint)

    submit = subparsers.add_parser("submit", help="运行本地 Python 测试")
    submit.add_argument("attempt_id", nargs="?")
    submit.add_argument("--solution")
    submit.add_argument("--timeout", type=float, default=3.0)
    submit.set_defaults(handler=command_submit)

    debrief = subparsers.add_parser("debrief", help="完成复盘并更新派生画像")
    debrief.add_argument("attempt_id", nargs="?")
    debrief.add_argument("--evidence", required=True)
    debrief.set_defaults(handler=command_debrief)

    abandon = subparsers.add_parser("abandon", help="放弃活跃 attempt 但保留证据")
    abandon.add_argument("attempt_id", nargs="?")
    abandon.add_argument("--reason", required=True)
    abandon.set_defaults(handler=command_abandon)

    subparsers.add_parser("status", help="查看知识轴与思维轴").set_defaults(handler=command_status)
    subparsers.add_parser("due", help="查看到期技能").set_defaults(handler=command_due)
    subparsers.add_parser("rebuild", help="从 outcome 重建 profile").set_defaults(handler=command_rebuild)
    subparsers.add_parser("validate", help="验证状态与证据引用").set_defaults(handler=command_validate)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.home is None:
        args.home = str(default_home())
    try:
        return int(args.handler(args))
    except CoachError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except RuntimeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
