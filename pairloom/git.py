"""Read a linear history without checking out files or parsing commit messages."""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path


class GitError(Exception):
    """Git was unavailable or did not return the expected machine format."""


@dataclass(frozen=True)
class Change:
    status: str
    path: str
    source: str | None = None

    @property
    def before(self) -> str:
        return self.source if self.status == "R" and self.source else self.path


@dataclass(frozen=True)
class Commit:
    oid: str
    changes: tuple[Change, ...]
    root: bool = False


def _read(repo: Path, *args: str) -> bytes:
    command = [
        "git",
        "--no-pager",
        "--no-optional-locks",
        "-C",
        str(repo),
        "-c",
        "log.showSignature=false",
        "-c",
        "core.fsmonitor=false",
        "-c",
        "color.ui=false",
        *args,
    ]
    try:
        proc = subprocess.run(
            command,
            capture_output=True,
            timeout=120,
            check=False,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_NO_LAZY_FETCH": "1"},
        )
    except FileNotFoundError as exc:
        raise GitError("Git was not found on PATH.") from exc
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GitError(f"Cannot read Git history: {exc}") from exc
    if proc.returncode:
        raise GitError(proc.stderr.decode("utf-8", "replace").strip() or "Git failed.")
    return proc.stdout


def _take(fields: Iterator[bytes]) -> bytes:
    try:
        return next(fields)
    except StopIteration as exc:
        raise GitError("Incomplete Git record.") from exc


def _path(fields: Iterator[bytes]) -> str:
    value = _take(fields)
    if not value:
        raise GitError("Empty path in Git output.")
    # Preserve undecodable bytes as distinct values, even on Windows.
    return value.decode("utf-8", "surrogateescape")


def _change(status: bytes, fields: Iterator[bytes]) -> Change:
    match = re.fullmatch(rb"\n?([ADMRTCUXB])\d*", status)
    if not match:
        raise GitError("Unexpected Git name-status record.")
    kind = match[1].decode("ascii")
    first = _path(fields)
    if kind in {"R", "C"}:
        return Change(kind, _path(fields), first)
    return Change(kind, first)


def _fields(raw: bytes) -> Iterator[bytes]:
    if raw and not raw.endswith(b"\0"):
        raise GitError("Git returned a truncated stream.")
    return iter(raw.split(b"\0")[:-1])


def parse_history(raw: bytes) -> list[Commit]:
    """Consume NUL fields by role. Even a path that looks like a marker is safe."""
    fields = _fields(raw)
    commits: list[Commit] = []
    token = next(fields, None)
    while token is not None:
        if token != b"":
            raise GitError("Missing Git commit separator.")
        oid, parents = _take(fields), _take(fields)
        if not re.fullmatch(rb"[0-9a-f]{40}(?:[0-9a-f]{24})?", oid):
            raise GitError("Malformed Git object name.")
        changes = []
        token = next(fields, None)
        while token not in (None, b""):
            changes.append(_change(token, fields))
            token = next(fields, None)
        commits.append(Commit(oid.decode("ascii"), tuple(changes), not parents))
    commits.reverse()
    return commits


_DIFF = (
    "--no-relative",
    "--name-status",
    "-z",
    "--find-renames=50%",
    "--no-ext-diff",
    "--no-textconv",
    "--ignore-submodules=all",
    "--no-color",
)


def history(repo: Path, window: int) -> list[Commit]:
    raw = _read(
        repo,
        "log",
        "--root",
        "--no-decorate",
        "--no-notes",
        "--first-parent",
        "--diff-merges=first-parent",
        "--format=%x00%H%x00%P",
        f"--max-count={window}",
        *_DIFF,
        "HEAD",
        "--",
    )
    return parse_history(raw)


def pending(repo: Path, working: bool = False) -> tuple[Change, ...]:
    """With working=True compare tracked worktree state (including index) to HEAD."""
    args = () if working else ("--cached",)
    fields = _fields(_read(repo, "diff", *args, *_DIFF, "HEAD", "--"))
    results = tuple(_change(status, fields) for status in fields)
    # A worktree diff against HEAD can report conflicted files as ordinary
    # modifications. The index still records the unresolved stages.
    if any(change.status == "U" for change in results) or (
        working and _read(repo, "ls-files", "--unmerged", "-z", "--")
    ):
        raise GitError("Resolve unmerged paths before reviewing changes.")
    return results
