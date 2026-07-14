from __future__ import annotations

from pathlib import Path

from algorithm_coach.catalog import get_problem, load_catalog
from algorithm_coach.judge import run_judge
from algorithm_coach.paths import default_catalog


def test_runner_passes_correct_solution(tmp_path: Path) -> None:
    problem = get_problem(load_catalog(default_catalog()), "pair-target-indices")
    solution = tmp_path / "solution.py"
    solution.write_text(
        "def solve(nums, target):\n"
        "    seen = {}\n"
        "    for index, value in enumerate(nums):\n"
        "        if target - value in seen:\n"
        "            return [seen[target - value], index]\n"
        "        seen[value] = index\n",
        encoding="utf-8",
    )
    result = run_judge(problem, solution, repair_number=1)
    assert result["passed"] is True
    assert result["public_passed"] is True
    assert result["hidden_passed"] is True


def test_runner_reports_wrong_answer_without_hidden_inputs(tmp_path: Path) -> None:
    problem = get_problem(load_catalog(default_catalog()), "pair-target-indices")
    solution = tmp_path / "solution.py"
    solution.write_text("def solve(nums, target):\n    return [0, 1]\n", encoding="utf-8")
    result = run_judge(problem, solution, repair_number=1)
    assert result["passed"] is False
    hidden_failures = [
        case
        for case in result["cases"]
        if case["visibility"] == "hidden" and not case["passed"]
    ]
    assert hidden_failures
    assert "expected" not in hidden_failures[0]
    assert "actual" not in hidden_failures[0]


def test_runner_times_out(tmp_path: Path) -> None:
    problem = get_problem(load_catalog(default_catalog()), "pair-target-indices")
    solution = tmp_path / "solution.py"
    solution.write_text(
        "def solve(nums, target):\n    while True:\n        pass\n",
        encoding="utf-8",
    )
    result = run_judge(problem, solution, repair_number=1, timeout_seconds=0.1)
    assert result["passed"] is False
    assert result["timed_out"] is True
