from __future__ import annotations

import json
import ntpath
import os
import shutil
import stat
import tempfile
import uuid
from pathlib import Path
from typing import Any

from .models import CoachError, default_profile, utc_now, validate_profile
from .paths import skill_root


def _validate_leaf_name(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise CoachError(f"{label} 无效")
    drive, _ = ntpath.splitdrive(value)
    if (
        value in {".", ".."}
        or ".." in value
        or "/" in value
        or "\\" in value
        or ":" in value
        or "\x00" in value
        or drive
    ):
        raise CoachError(f"{label} 无效")
    return value


def json_bytes(value: dict[str, Any]) -> bytes:
    text = json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    return text.encode("utf-8")


def read_json_bytes(value: bytes, label: str) -> dict[str, Any]:
    try:
        decoded = value.decode("utf-8")
        payload = json.loads(decoded)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CoachError(f"JSON 无效 {label}: {exc}") from exc
    if not isinstance(payload, dict):
        raise CoachError(f"JSON 顶层必须是对象: {label}")
    return payload


def read_json(path: Path) -> dict[str, Any]:
    try:
        value = path.read_bytes()
    except FileNotFoundError as exc:
        raise CoachError(f"文件不存在: {path}") from exc
    return read_json_bytes(value, str(path))


def atomic_write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    raw_fd_open = True
    try:
        handle = os.fdopen(fd, "wb")
        raw_fd_open = False
        with handle:
            handle.write(json_bytes(value))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    except Exception:
        if raw_fd_open:
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass
        raise


def _require_secure_dir_fd_support() -> None:
    required_flags = ("O_DIRECTORY", "O_NOFOLLOW")
    required_dir_fd = (os.open, os.stat, os.unlink, os.rename)
    if (
        any(not hasattr(os, name) for name in required_flags)
        or any(function not in os.supports_dir_fd for function in required_dir_fd)
        or os.stat not in os.supports_follow_symlinks
    ):
        raise CoachError("当前平台不支持安全的 attempt dir_fd 操作")


class TrustedAttemptDirectory:
    def __init__(
        self,
        home: Path,
        attempt_id: str,
        home_fd: int,
        attempts_fd: int,
        attempt_fd: int,
    ):
        self.home = home
        self.attempt_id = attempt_id
        self.home_fd = home_fd
        self.attempts_fd = attempts_fd
        self.attempt_fd = attempt_fd

    @staticmethod
    def _directory_flags() -> int:
        return (
            os.O_RDONLY
            | os.O_DIRECTORY
            | os.O_NOFOLLOW
            | getattr(os, "O_CLOEXEC", 0)
        )

    @staticmethod
    def _require_directory_fd(fd: int, label: str) -> os.stat_result:
        metadata = os.fstat(fd)
        if not stat.S_ISDIR(metadata.st_mode):
            raise CoachError(f"{label} 必须是目录")
        return metadata

    @classmethod
    def open(cls, home: Path, attempt_id: str) -> "TrustedAttemptDirectory":
        _require_secure_dir_fd_support()
        flags = cls._directory_flags()
        opened: list[int] = []
        success = False
        try:
            home_fd = os.open(home, flags)
            opened.append(home_fd)
            cls._require_directory_fd(home_fd, "状态目录")
            attempts_fd = os.open("attempts", flags, dir_fd=home_fd)
            opened.append(attempts_fd)
            cls._require_directory_fd(attempts_fd, "attempts 目录")
            attempt_fd = os.open(attempt_id, flags, dir_fd=attempts_fd)
            opened.append(attempt_fd)
            cls._require_directory_fd(attempt_fd, "attempt 目录")
            result = cls(home, attempt_id, home_fd, attempts_fd, attempt_fd)
            result.verify_binding()
            success = True
            return result
        except OSError as exc:
            raise CoachError("无法安全打开 attempt 目录") from exc
        finally:
            if not success:
                for fd in reversed(opened):
                    try:
                        os.close(fd)
                    except OSError:
                        pass

    @staticmethod
    def _same_directory_entry(entry: os.stat_result, opened: os.stat_result) -> bool:
        return bool(
            stat.S_ISDIR(entry.st_mode)
            and entry.st_dev == opened.st_dev
            and entry.st_ino == opened.st_ino
        )

    def verify_binding(self) -> None:
        try:
            home_entry = os.stat(self.home, follow_symlinks=False)
            attempts_entry = os.stat(
                "attempts",
                dir_fd=self.home_fd,
                follow_symlinks=False,
            )
            attempt_entry = os.stat(
                self.attempt_id,
                dir_fd=self.attempts_fd,
                follow_symlinks=False,
            )
            if not self._same_directory_entry(home_entry, os.fstat(self.home_fd)):
                raise CoachError("状态目录路径绑定已变化")
            if not self._same_directory_entry(attempts_entry, os.fstat(self.attempts_fd)):
                raise CoachError("attempts 目录路径绑定已变化")
            if not self._same_directory_entry(attempt_entry, os.fstat(self.attempt_fd)):
                raise CoachError("attempt 目录路径绑定已变化")
        except OSError as exc:
            raise CoachError("attempt 目录路径绑定无法确认") from exc

    def _open_regular(self, filename: str) -> int:
        safe_name = _validate_leaf_name(filename, "attempt 文件名")
        self.verify_binding()
        flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)
        try:
            fd = os.open(safe_name, flags, dir_fd=self.attempt_fd)
        except OSError as exc:
            raise CoachError(f"无法安全打开 attempt 文件: {safe_name}") from exc
        try:
            metadata = os.fstat(fd)
            if not stat.S_ISREG(metadata.st_mode):
                raise CoachError(f"attempt 文件必须是普通文件: {safe_name}")
            if metadata.st_nlink != 1:
                raise CoachError(f"attempt 文件不能有多个硬链接: {safe_name}")
            return fd
        except Exception:
            os.close(fd)
            raise

    def read_bytes(self, filename: str) -> bytes:
        fd = self._open_regular(filename)
        try:
            chunks: list[bytes] = []
            while True:
                chunk = os.read(fd, 64 * 1024)
                if not chunk:
                    break
                chunks.append(chunk)
        finally:
            os.close(fd)
        self.verify_binding()
        return b"".join(chunks)

    def replace_bytes(self, filename: str, value: bytes) -> None:
        safe_name = _validate_leaf_name(filename, "attempt 文件名")
        self.verify_binding()
        temp_name = f".{safe_name}.{uuid.uuid4().hex}.tmp"
        flags = (
            os.O_WRONLY
            | os.O_CREAT
            | os.O_EXCL
            | os.O_NOFOLLOW
            | getattr(os, "O_CLOEXEC", 0)
        )
        fd = -1
        temp_exists = False
        try:
            fd = os.open(temp_name, flags, 0o600, dir_fd=self.attempt_fd)
            temp_exists = True
            metadata = os.fstat(fd)
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
                raise CoachError("attempt 临时文件不安全")
            view = memoryview(value)
            written = 0
            while written < len(view):
                count = os.write(fd, view[written:])
                if count <= 0:
                    raise OSError("attempt 临时文件写入停止")
                written += count
            os.fsync(fd)
            os.close(fd)
            fd = -1
            self.verify_binding()
            os.rename(
                temp_name,
                safe_name,
                src_dir_fd=self.attempt_fd,
                dst_dir_fd=self.attempt_fd,
            )
            temp_exists = False
            os.fsync(self.attempt_fd)
            replaced_fd = self._open_regular(safe_name)
            os.close(replaced_fd)
            self.verify_binding()
        finally:
            if fd >= 0:
                os.close(fd)
            if temp_exists:
                try:
                    os.unlink(temp_name, dir_fd=self.attempt_fd)
                except FileNotFoundError:
                    pass

    def __enter__(self) -> "TrustedAttemptDirectory":
        return self

    def __exit__(self, *_args: object) -> None:
        for fd in (self.attempt_fd, self.attempts_fd, self.home_fd):
            try:
                os.close(fd)
            except OSError:
                pass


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

    @staticmethod
    def _validate_leaf_name(value: object, label: str) -> str:
        return _validate_leaf_name(value, label)

    @staticmethod
    def _validate_directory(path: Path, label: str, *, allow_missing: bool) -> None:
        try:
            metadata = path.lstat()
        except FileNotFoundError:
            if allow_missing:
                return
            raise CoachError(f"{label} 不存在: {path}") from None
        if stat.S_ISLNK(metadata.st_mode):
            raise CoachError(f"{label} 不能是 symlink: {path}")
        if not stat.S_ISDIR(metadata.st_mode):
            raise CoachError(f"{label} 必须是目录: {path}")

    @staticmethod
    def _resolve_path(path: Path, label: str, *, strict: bool) -> Path:
        try:
            return path.resolve(strict=strict)
        except (OSError, RuntimeError) as exc:
            raise CoachError(f"{label} 无法安全解析: {path}") from exc

    def attempt_dir(self, attempt_id: str) -> Path:
        safe_id = self._validate_leaf_name(attempt_id, "attempt ID")
        self._validate_directory(self.attempts_dir, "attempts 目录", allow_missing=False)
        home_root = self._resolve_path(self.home, "状态目录", strict=True)
        attempts_root = self._resolve_path(
            self.attempts_dir,
            "attempts 目录",
            strict=True,
        )
        if attempts_root.parent != home_root:
            raise CoachError("attempts 目录越界")
        candidate = self.attempts_dir / safe_id
        if candidate.parent != self.attempts_dir:
            raise CoachError("attempt 目录越界")
        self._validate_directory(candidate, "attempt 目录", allow_missing=True)
        candidate_root = self._resolve_path(candidate, "attempt 目录", strict=False)
        if candidate_root.parent != attempts_root:
            raise CoachError("attempt 目录越界")
        return candidate

    def attempt_file(
        self,
        attempt_id: str,
        filename: str,
        *,
        allow_missing: bool = False,
    ) -> Path:
        safe_name = self._validate_leaf_name(filename, "attempt 文件名")
        directory = self.attempt_dir(attempt_id)
        self._validate_directory(directory, "attempt 目录", allow_missing=False)
        path = directory / safe_name
        if path.parent != directory:
            raise CoachError("attempt 文件越界")
        try:
            metadata = path.lstat()
        except FileNotFoundError:
            if allow_missing:
                return path
            raise CoachError(f"attempt 文件不存在: {path}") from None
        if stat.S_ISLNK(metadata.st_mode):
            raise CoachError(f"attempt 文件不能是 symlink: {path}")
        if not stat.S_ISREG(metadata.st_mode):
            raise CoachError(f"attempt 文件必须是普通文件: {path}")
        if metadata.st_nlink != 1:
            raise CoachError(f"attempt 文件不能有多个硬链接: {path}")
        directory_root = self._resolve_path(directory, "attempt 目录", strict=True)
        file_root = self._resolve_path(path, "attempt 文件", strict=not allow_missing)
        if file_root.parent != directory_root:
            raise CoachError("attempt 文件越界")
        return path

    def open_trusted_attempt(self, attempt_id: str) -> TrustedAttemptDirectory:
        safe_id = self._validate_leaf_name(attempt_id, "attempt ID")
        return TrustedAttemptDirectory.open(self.home, safe_id)

    def load_session(self, attempt_id: str) -> dict[str, Any]:
        with self.open_trusted_attempt(attempt_id) as attempt:
            return read_json_bytes(attempt.read_bytes("session.json"), "session.json")

    def save_session(self, session: dict[str, Any]) -> None:
        attempt_id = session.get("attempt_id")
        if not isinstance(attempt_id, str):
            raise CoachError("session 缺少 attempt_id")
        with self.open_trusted_attempt(attempt_id) as attempt:
            attempt.replace_bytes("session.json", json_bytes(session))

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

    def append_reflection(
        self,
        attempt_id: str,
        level: int,
        reflection: str,
        timestamp: str,
    ) -> None:
        with self.open_trusted_attempt(attempt_id) as attempt:
            original = attempt.read_bytes("attempt.md")
            record = f"\n- {timestamp} / L{level} 前：{reflection.strip()}\n".encode("utf-8")
            attempt.replace_bytes("attempt.md", original + record)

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
