from __future__ import annotations

from pathlib import Path

import pytest

from algorithm_coach.catalog import get_problem, load_catalog
from algorithm_coach.models import CoachError
from algorithm_coach.paths import default_catalog
from algorithm_coach.store import CoachStore


def test_store_enforces_one_active_attempt(tmp_path: Path) -> None:
    store = CoachStore(tmp_path / "state")
    assert store.initialize() is True
    assert store.initialize() is False
    problem = get_problem(load_catalog(default_catalog()), "pair-target-indices")
    session, directory = store.create_attempt(problem)

    assert (directory / "attempt.md").is_file()
    assert (directory / "solution.py").is_file()
    assert store.load_profile()["active_attempt"] == session["attempt_id"]
    with pytest.raises(CoachError, match="已有活跃 attempt"):
        store.create_attempt(problem)


def test_attempt_template_does_not_reveal_target_skill(tmp_path: Path) -> None:
    store = CoachStore(tmp_path / "state")
    store.initialize()
    problem = get_problem(load_catalog(default_catalog()), "first-true-index")
    _, directory = store.create_attempt(problem)
    text = (directory / "attempt.md").read_text(encoding="utf-8")
    assert "binary-search.boundary-invariant" not in text
    assert "target_skills" not in text
