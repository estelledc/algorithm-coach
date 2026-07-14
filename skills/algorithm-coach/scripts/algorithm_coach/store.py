from __future__ import annotations

import json
import os
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Any

from .models import CoachError, default_profile, utc_now, validate_profile
from .paths import skill_root


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise CoachError(f"文件不存在: {path}") from exc
    except json.JSONDecodeError as exc:
        raise CoachError(f"JSON 无效 {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise CoachError(f"JSON 顶层必须是对象: {path}")
    return value


def atomic_write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    except Exception:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise


class CoachStore:
    def __init__(self, home: Path):
        self.home = home.expanduser().resolve()
        self.profile_path = self.home / "profile.json"
        self.attempts_dir = self.home / "attempts"

    def initialize(self) -> bool:
        self.attempts_dir.mkdir(parents=True, exist_ok=True)
        if self.profile_path.exists():
            validate_profile(self.load_profile())
            return False
        atomic_write_json(self.profile_path, default_profile())
        return True

    def load_profile(self) -> dict[str, Any]:
        profile = read_json(self.profile_path)
        validate_profile(profile)
        return profile

    def save_profile(self, profile: dict[str, Any]) -> None:
        profile["updated_at"] = utc_now()
        validate_profile(profile)
        atomic_write_json(self.profile_path, profile)

    def attempt_dir(self, attempt_id: str) -> Path:
        if not attempt_id or "/" in attempt_id or ".." in attempt_id:
            raise CoachError("attempt ID 无效")
        return self.attempts_dir / attempt_id

    def load_session(self, attempt_id: str) -> dict[str, Any]:
        return read_json(self.attempt_dir(attempt_id) / "session.json")

    def save_session(self, session: dict[str, Any]) -> None:
        attempt_id = session.get("attempt_id")
        if not isinstance(attempt_id, str):
            raise CoachError("session 缺少 attempt_id")
        atomic_write_json(self.attempt_dir(attempt_id) / "session.json", session)

    def create_attempt(self, problem: dict[str, Any]) -> tuple[dict[str, Any], Path]:
        profile = self.load_profile()
        if profile.get("active_attempt"):
            raise CoachError(f"已有活跃 attempt: {profile['active_attempt']}")

        started_at = utc_now()
        attempt_id = (
            started_at[:10].replace("-", "")
            + "-"
            + problem["id"]
            + "-"
            + uuid.uuid4().hex[:8]
        )
        destination = self.attempt_dir(attempt_id)
        destination.mkdir(parents=True, exist_ok=False)

        session = {
            "schema_version": 1,
            "attempt_id": attempt_id,
            "problem_id": problem["id"],
            "problem_version": problem["version"],
            "title": problem["title"],
            "difficulty": problem["difficulty"],
            "novelty": problem["novelty"],
            "target_skills": list(problem["target_skills"]),
            "started_at": started_at,
            "status": "active",
            "hints_revealed": 0,
            "hint_history": [],
            "submissions": [],
            "full_solution_seen": False,
        }

        template = (skill_root() / "assets" / "attempt-template.md").read_text(encoding="utf-8")
        attempt_text = template.format(
            title=problem["title"],
            attempt_id=attempt_id,
            problem_version=problem["version"],
            started_at=started_at,
            prompt=problem["prompt"],
            constraints="\n".join(f"- {item}" for item in problem["constraints"]),
            entrypoint=problem["entrypoint"],
            signature=problem["signature"],
        )
        (destination / "attempt.md").write_text(attempt_text, encoding="utf-8")
        (destination / "solution.py").write_text(
            f"def {problem['entrypoint']}{problem['signature']}:\n"
            "    # 先在 attempt.md 写清思路与不变量，再实现。\n"
            "    raise NotImplementedError\n",
            encoding="utf-8",
        )
        shutil.copyfile(
            skill_root() / "assets" / "debrief-template.json",
            destination / "debrief.example.json",
        )
        self.save_session(session)
        profile["active_attempt"] = attempt_id
        self.save_profile(profile)
        return session, destination

    def append_reflection(self, attempt_id: str, level: int, reflection: str, timestamp: str) -> None:
        path = self.attempt_dir(attempt_id) / "attempt.md"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(f"\n- {timestamp} / L{level} 前：{reflection.strip()}\n")
            handle.flush()
            os.fsync(handle.fileno())

    def next_judge_path(self, attempt_id: str) -> Path:
        existing = sorted(self.attempt_dir(attempt_id).glob("judge-*.json"))
        return self.attempt_dir(attempt_id) / f"judge-{len(existing) + 1:03d}.json"

    def latest_judge_path(self, attempt_id: str) -> Path:
        existing = sorted(self.attempt_dir(attempt_id).glob("judge-*.json"))
        if not existing:
            raise CoachError("尚未运行 submit，不能完成 debrief")
        return existing[-1]

    def outcome_paths(self) -> list[Path]:
        return sorted(self.attempts_dir.glob("*/outcome.json"))

    def active_sessions(self) -> list[dict[str, Any]]:
        sessions: list[dict[str, Any]] = []
        for path in sorted(self.attempts_dir.glob("*/session.json")):
            session = read_json(path)
            if session.get("status") == "active":
                sessions.append(session)
        return sessions

    def clear_active(self, attempt_id: str) -> None:
        profile = self.load_profile()
        if profile.get("active_attempt") == attempt_id:
            profile["active_attempt"] = None
            self.save_profile(profile)
