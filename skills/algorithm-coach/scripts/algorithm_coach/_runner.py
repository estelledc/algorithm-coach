"""Isolated-process runner. It is a timeout boundary, not a security sandbox."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import traceback
from pathlib import Path
from typing import Any


def normalize(value: Any) -> Any:
    if isinstance(value, tuple):
        return [normalize(item) for item in value]
    if isinstance(value, list):
        return [normalize(item) for item in value]
    if isinstance(value, dict):
        return {str(key): normalize(item) for key, item in value.items()}
    return value


def main() -> int:
    request = json.loads(sys.stdin.read())
    solution_path = Path(request["solution_path"])
    captured = io.StringIO()
    try:
        spec = importlib.util.spec_from_file_location("candidate_solution", solution_path)
        if spec is None or spec.loader is None:
            raise RuntimeError("无法加载 solution.py")
        module = importlib.util.module_from_spec(spec)
        with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
            spec.loader.exec_module(module)
        function = getattr(module, request["entrypoint"])
    except BaseException as exc:  # candidate code may call SystemExit
        print(json.dumps({"fatal": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc()}))
        return 0

    results = []
    for case in request["cases"]:
        try:
            with contextlib.redirect_stdout(captured), contextlib.redirect_stderr(captured):
                actual = function(*case["args"])
            actual = normalize(actual)
            expected = normalize(case["expected"])
            results.append(
                {
                    "name": case["name"],
                    "visibility": case["visibility"],
                    "passed": actual == expected,
                    "actual": actual,
                    "expected": expected,
                    "error": None,
                }
            )
        except BaseException as exc:
            results.append(
                {
                    "name": case["name"],
                    "visibility": case["visibility"],
                    "passed": False,
                    "actual": None,
                    "expected": normalize(case["expected"]),
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
    print(json.dumps({"results": results, "captured_output": captured.getvalue()[-2000:]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
