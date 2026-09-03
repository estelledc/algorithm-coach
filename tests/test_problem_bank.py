from __future__ import annotations

import copy
import subprocess
import sys
from pathlib import Path

from algorithm_coach.catalog import load_catalog
from algorithm_coach.judge import run_judge
from algorithm_coach.paths import default_catalog
from algorithm_coach.scheduler import prerequisites_met, select_next
from algorithm_coach.models import default_profile

EDITORIAL_FIELDS = ("approach", "invariant", "complexity", "pitfalls", "transfer")

# Slots that must stay in the bank because other tests bind to them by ID.
PINNED_IDS = {
    "pair-target-indices",
    "pair-difference-indices",
    "first-true-index",
    "last-false-index",
    "longest-distinct-span",
    "longest-two-kinds-span",
}


def _problems() -> list[dict]:
    return load_catalog(default_catalog())


def test_bank_covers_the_full_hot100_reference_set() -> None:
    problems = _problems()
    assert len(problems) >= 100

    # LeetCode "hot 100" numbers, grouped as published by the study plan.
    expected = {
        1, 49, 128,
        283, 11, 15, 42,
        3, 438,
        560, 239, 76,
        53, 56, 189, 238, 41,
        73, 54, 48, 240,
        160, 206, 234, 141, 142, 21, 2, 19, 24, 25, 138, 148, 23, 146,
        94, 104, 226, 101, 543, 102, 108, 98, 230, 199, 114, 105, 437, 236, 124,
        200, 994, 207, 208,
        46, 78, 17, 39, 22, 79, 131, 51,
        35, 74, 34, 33, 153, 4,
        20, 155, 394, 739, 84,
        215, 347, 295,
        121, 55, 45, 763,
        70, 118, 198, 279, 322, 139, 300, 152, 416, 32,
        62, 64, 5, 1143, 72,
        136, 169, 75, 31, 287,
    }
    assert len(expected) == 100

    referenced: set[int] = set()
    for problem in problems:
        for line in problem["prompt"].splitlines():
            if "LeetCode" in line:
                digits = line.split("LeetCode", 1)[1].split(".", 1)[0].strip()
                if digits.isdigit():
                    referenced.add(int(digits))

    # Three hot100 slots are covered by the original abstracted problems that
    # predate the bulk import and deliberately carry no reference line.
    abstracted = {1, 35, 3}
    assert expected - (referenced | abstracted) == set()


def test_pinned_problem_ids_remain_available() -> None:
    ids = {problem["id"] for problem in _problems()}
    assert PINNED_IDS <= ids


def test_every_problem_keeps_a_complete_editorial() -> None:
    for problem in _problems():
        editorial = problem.get("editorial")
        assert isinstance(editorial, dict), problem["id"]
        missing = [key for key in EDITORIAL_FIELDS if not editorial.get(key)]
        assert not missing, (problem["id"], missing)
        assert set(editorial) == set(EDITORIAL_FIELDS), problem["id"]


def test_editorial_never_reaches_the_attempt_file(tmp_path: Path) -> None:
    """The editorial is post-mortem material and must not leak into an attempt."""
    from algorithm_coach.store import CoachStore

    store = CoachStore(tmp_path)
    store.initialize()
    problem = next(p for p in _problems() if p["id"] == "connected-region-count")
    _, directory = store.create_attempt(problem)
    rendered = (directory / "attempt.md").read_text(encoding="utf-8")
    for value in problem["editorial"].values():
        assert value not in rendered


def test_every_problem_has_runnable_cases_and_stable_shape() -> None:
    for problem in _problems():
        assert problem["entrypoint"] == "solve", problem["id"]
        assert problem["difficulty"] in (1, 2, 3, 5), problem["id"]
        assert problem["novelty"] in ("baseline", "near_transfer"), problem["id"]
        assert problem["source"] == {"kind": "original", "license": "MIT"}
        assert len(problem["public_cases"]) >= 2, problem["id"]
        assert len(problem["hidden_cases"]) >= 2, problem["id"]
        names = [
            case["name"]
            for case in problem["public_cases"] + problem["hidden_cases"]
        ]
        assert len(names) == len(set(names)), problem["id"]


def test_prerequisites_are_satisfiable_by_another_problem() -> None:
    problems = _problems()
    providers: dict[str, set[str]] = {}
    for problem in problems:
        for skill in problem["target_skills"]:
            providers.setdefault(skill, set()).add(problem["id"])
    for problem in problems:
        for prerequisite in problem["prerequisites"]:
            skill = prerequisite["skill"]
            others = providers.get(skill, set()) - {problem["id"]}
            assert others, (problem["id"], skill)


def test_first_selection_is_reachable_without_prior_evidence() -> None:
    problems = _problems()
    profile = default_profile("2026-09-03T00:00:00+00:00")
    problem, _ = select_next(problems, profile, today=None)
    assert prerequisites_met(problem, profile)
    assert problem["novelty"] == "baseline"


def test_reference_solution_shipped_for_each_case_is_self_consistent() -> None:
    """Expected values must be reproducible, not hand-written.

    A tiny sample is judged through the real runner so a regression in the
    case payload shape (args no longer JSON-encodable, wrong arity) fails here
    rather than during a live attempt.
    """
    problems = {problem["id"]: problem for problem in _problems()}
    sample = {
        "connected-region-count": (
            "def solve(grid):\n"
            "    if not grid or not grid[0]:\n"
            "        return 0\n"
            "    board = [list(row) for row in grid]\n"
            "    rows, cols = len(board), len(board[0])\n"
            "    count = 0\n"
            "    for row in range(rows):\n"
            "        for col in range(cols):\n"
            "            if board[row][col] != 1:\n"
            "                continue\n"
            "            count += 1\n"
            "            stack = [(row, col)]\n"
            "            board[row][col] = 0\n"
            "            while stack:\n"
            "                y, x = stack.pop()\n"
            "                for ny, nx in ((y+1, x), (y-1, x), (y, x+1), (y, x-1)):\n"
            "                    if 0 <= ny < rows and 0 <= nx < cols and board[ny][nx] == 1:\n"
            "                        board[ny][nx] = 0\n"
            "                        stack.append((ny, nx))\n"
            "    return count\n"
        ),
        "unpaired-value": (
            "def solve(nums):\n"
            "    result = 0\n"
            "    for value in nums:\n"
            "        result ^= value\n"
            "    return result\n"
        ),
    }
    for problem_id, source in sample.items():
        problem = problems[problem_id]
        path = Path(__file__).parent / "__pycache__" / f"_ref_{problem_id}.py"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
        result = run_judge(problem, path, 1, timeout_seconds=10.0)
        assert result["passed"], (problem_id, result)
