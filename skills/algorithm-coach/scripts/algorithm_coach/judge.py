from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from .models import CoachError, utc_now


def _case_payload(problem: dict[str, Any]) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for visibility, key in (("public", "public_cases"), ("hidden", "hidden_cases")):
        for case in problem.get(key, []):
            cases.append({**case, "visibility": visibility})
    return cases


def run_judge(
    problem: dict[str, Any],
    solution_path: Path,
    repair_number: int,
    timeout_seconds: float = 3.0,
) -> dict[str, Any]:
    if not solution_path.is_file():
        raise CoachError(f"solution 文件不存在: {solution_path}")
    source = solution_path.read_bytes()
    request = {
        "solution_path": str(solution_path.resolve()),
        "entrypoint": problem["entrypoint"],
        "cases": _case_payload(problem),
    }
    runner = Path(__file__).with_name("_runner.py")
    try:
        completed = subprocess.run(
            [sys.executable, "-I", str(runner)],
            input=json.dumps(request, ensure_ascii=False),
            text=True,
            capture_output=True,
            timeout=timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "schema_version": 1,
            "run_at": utc_now(),
            "solution_sha256": hashlib.sha256(source).hexdigest(),
            "repair_number": repair_number,
            "passed": False,
            "public_passed": False,
            "hidden_passed": False,
            "timed_out": True,
            "fatal": f"超过 {timeout_seconds:g}s 超时",
            "cases": [],
        }
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise CoachError(
            f"runner 输出无法解析（exit={completed.returncode}）: {completed.stderr[-500:]}"
        ) from exc

    results = payload.get("results", [])
    public = [item for item in results if item.get("visibility") == "public"]
    hidden = [item for item in results if item.get("visibility") == "hidden"]
    public_passed = bool(public) and all(item.get("passed") for item in public)
    hidden_passed = bool(hidden) and all(item.get("passed") for item in hidden)

    redacted_cases = []
    for item in results:
        record = {
            "name": item.get("name"),
            "visibility": item.get("visibility"),
            "passed": bool(item.get("passed")),
            "error": item.get("error"),
        }
        if item.get("visibility") == "public":
            record["actual"] = item.get("actual")
            record["expected"] = item.get("expected")
        redacted_cases.append(record)

    return {
        "schema_version": 1,
        "run_at": utc_now(),
        "solution_sha256": hashlib.sha256(source).hexdigest(),
        "repair_number": repair_number,
        "passed": not payload.get("fatal") and public_passed and hidden_passed,
        "public_passed": public_passed,
        "hidden_passed": hidden_passed,
        "timed_out": False,
        "fatal": payload.get("fatal"),
        "captured_output": payload.get("captured_output", ""),
        "cases": redacted_cases,
    }
