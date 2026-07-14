from __future__ import annotations

from pathlib import Path

from algorithm_coach.paths import default_home


def test_default_home_prefers_explicit_environment(monkeypatch, tmp_path: Path) -> None:
    explicit = tmp_path / "explicit"
    monkeypatch.setenv("ALGORITHM_COACH_HOME", str(explicit))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    assert default_home() == explicit.resolve()


def test_default_home_honors_xdg_data_home(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.delenv("ALGORITHM_COACH_HOME", raising=False)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    assert default_home() == (tmp_path / "xdg" / "algorithm-coach").resolve()
