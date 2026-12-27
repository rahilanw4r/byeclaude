"""Shared fixtures and helpers for isolated temporary Git repository tests."""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest


def git(repo: Path, *args: str, env_extra: dict[str, str] | None = None) -> str:
    """Run a Git command in ``repo`` for test setup and assertions."""
    env = os.environ.copy()
    env.setdefault("GIT_AUTHOR_NAME", "Alice Example")
    env.setdefault("GIT_AUTHOR_EMAIL", "alice@example.com")
    env.setdefault("GIT_COMMITTER_NAME", "Alice Example")
    env.setdefault("GIT_COMMITTER_EMAIL", "alice@example.com")
    env.setdefault("GIT_AUTHOR_DATE", "2025-01-15T10:00:00+00:00")
    env.setdefault("GIT_COMMITTER_DATE", "2025-01-15T10:00:00+00:00")
    if env_extra:
        env.update(env_extra)
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
    )
    return result.stdout.strip()


@pytest.fixture
def make_repo(tmp_path: Path) -> Callable[[str], Path]:
    """Factory creating isolated temporary Git repositories initialized on ``main``."""

    def _create(name: str = "repo") -> Path:
        repo = tmp_path / name
        repo.mkdir(parents=True, exist_ok=True)
        git(repo, "init", "-b", "main")
        git(repo, "config", "user.name", "Alice Example")
        git(repo, "config", "user.email", "alice@example.com")
        return repo

    return _create


@pytest.fixture
def commit_file() -> Callable[..., str]:
    """Helper to write a file and commit it with deterministic author/committer metadata."""

    def _commit(
        repo: Path,
        filename: str,
        content: str,
        message: str,
        *,
        author_date: str = "2025-01-15T10:00:00+00:00",
        committer_date: str | None = None,
        author_name: str = "Alice Example",
        author_email: str = "alice@example.com",
    ) -> str:
        path = repo / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        git(repo, "add", filename)
        git(
            repo,
            "commit",
            "--allow-empty-message",
            "-m",
            message,
            env_extra={
                "GIT_AUTHOR_NAME": author_name,
                "GIT_AUTHOR_EMAIL": author_email,
                "GIT_AUTHOR_DATE": author_date,
                "GIT_COMMITTER_NAME": author_name,
                "GIT_COMMITTER_EMAIL": author_email,
                "GIT_COMMITTER_DATE": committer_date or author_date,
            },
        )
        return git(repo, "rev-parse", "HEAD")

    return _commit
