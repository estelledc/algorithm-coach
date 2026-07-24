from __future__ import annotations

import os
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


@pytest.mark.parametrize(
    "attempt_id",
    [
        ".",
        "..",
        "../outside",
        r"..\outside",
        "/absolute",
        "//server/share",
        r"\\server\share",
        "C:outside",
        r"C:\outside",
    ],
)
def test_attempt_dir_rejects_posix_and_windows_path_forms(
    tmp_path: Path,
    attempt_id: str,
) -> None:
    store = CoachStore(tmp_path / "state")
    store.initialize()

    with pytest.raises(CoachError, match="attempt ID 无效"):
        store.attempt_dir(attempt_id)


def test_attempt_dir_rejects_symlink_to_outside_home(tmp_path: Path) -> None:
    store = CoachStore(tmp_path / "state")
    store.initialize()
    outside = tmp_path / "outside-attempt"
    outside.mkdir()
    sentinel = outside / "attempt.md"
    sentinel.write_text("outside", encoding="utf-8")
    (store.attempts_dir / "linked-attempt").symlink_to(
        outside,
        target_is_directory=True,
    )

    with pytest.raises(CoachError, match="无法安全打开 attempt 目录"):
        store.append_reflection("linked-attempt", 1, "reflection", "timestamp")
    assert sentinel.read_text(encoding="utf-8") == "outside"


def test_attempts_root_rejects_symlink_to_outside_home(tmp_path: Path) -> None:
    store = CoachStore(tmp_path / "state")
    store.initialize()
    outside = tmp_path / "outside-attempts"
    outside.mkdir()
    store.attempts_dir.rmdir()
    store.attempts_dir.symlink_to(outside, target_is_directory=True)

    with pytest.raises(CoachError, match="attempts 目录 .*symlink"):
        store.attempt_dir("safe-attempt")
    assert list(outside.iterdir()) == []


def test_attempt_file_rejects_symlink_and_does_not_touch_external_target(
    tmp_path: Path,
) -> None:
    store = CoachStore(tmp_path / "state")
    store.initialize()
    problem = get_problem(load_catalog(default_catalog()), "first-true-index")
    session, directory = store.create_attempt(problem)
    external = tmp_path / "external.md"
    external.write_text("outside", encoding="utf-8")
    attempt_path = directory / "attempt.md"
    attempt_path.unlink()
    attempt_path.symlink_to(external)

    with pytest.raises(CoachError, match="无法安全打开 attempt 文件"):
        store.append_reflection(session["attempt_id"], 1, "reflection", "timestamp")
    assert external.read_text(encoding="utf-8") == "outside"


def test_attempt_file_rejects_hardlink_and_does_not_touch_external_target(
    tmp_path: Path,
) -> None:
    store = CoachStore(tmp_path / "state")
    store.initialize()
    problem = get_problem(load_catalog(default_catalog()), "first-true-index")
    session, directory = store.create_attempt(problem)
    external = tmp_path / "external-hardlink.md"
    external.write_text("outside", encoding="utf-8")
    attempt_path = directory / "attempt.md"
    attempt_path.unlink()
    os.link(external, attempt_path)

    with pytest.raises(CoachError, match="多个硬链接"):
        store.append_reflection(session["attempt_id"], 1, "reflection", "timestamp")
    assert external.read_text(encoding="utf-8") == "outside"


def test_session_file_rejects_symlink_and_non_regular_file(tmp_path: Path) -> None:
    store = CoachStore(tmp_path / "state")
    store.initialize()
    problem = get_problem(load_catalog(default_catalog()), "first-true-index")
    session, directory = store.create_attempt(problem)
    session_path = directory / "session.json"
    external = tmp_path / "external-session.json"
    external.write_text('{"outside":true}', encoding="utf-8")
    session_path.unlink()
    session_path.symlink_to(external)

    with pytest.raises(CoachError, match="无法安全打开 attempt 文件"):
        store.load_session(session["attempt_id"])
    assert external.read_text(encoding="utf-8") == '{"outside":true}'

    session_path.unlink()
    session_path.mkdir()
    with pytest.raises(CoachError, match="attempt 文件必须是普通文件"):
        store.load_session(session["attempt_id"])


def test_trusted_attempt_fails_closed_without_required_platform_primitives(
    tmp_path: Path,
    monkeypatch,
) -> None:
    store = CoachStore(tmp_path / "state")
    store.initialize()
    problem = get_problem(load_catalog(default_catalog()), "first-true-index")
    session, _ = store.create_attempt(problem)
    monkeypatch.delattr(os, "O_NOFOLLOW")

    with pytest.raises(CoachError, match="不支持安全的 attempt dir_fd"):
        store.load_session(session["attempt_id"])
