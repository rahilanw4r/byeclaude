"""Tests for repository validation, inspection, and safety guards."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from tests.conftest import git

from byeclaude.exceptions import (
    DirtyWorkingTreeError,
    RepositoryError,
    ShallowRepositoryError,
)
from byeclaude.git import redact_secrets
from byeclaude.repository import (
    inspect_repository,
    resolve_repository,
    sanitize_url,
    select_local_refs,
    validate_for_rewrite,
    validate_ref_name,
)


def test_resolve_invalid_path_and_non_git_dir(tmp_path: Path) -> None:
    with pytest.raises(RepositoryError):
        resolve_repository(str(tmp_path / "does-not-exist"))

    plain = tmp_path / "plain"
    plain.mkdir()
    with pytest.raises(RepositoryError):
        resolve_repository(str(plain))


def test_inspect_repository_clean_and_dirty(
    make_repo: Callable[[str], Path], commit_file: Callable[..., str]
) -> None:
    repo = make_repo("inspect")
    commit_file(repo, "a.txt", "hello\n", "Initial commit")
    git(repo, "tag", "v1.0.0")
    git(repo, "remote", "add", "origin", "https://user:secret@github.com/example/repo.git")

    status = inspect_repository(repo)
    assert status.root == repo.resolve()
    assert status.current_branch == "main"
    assert not status.is_detached
    assert not status.is_shallow
    assert not status.is_dirty
    assert status.commit_count == 1
    assert len(status.branches) == 1
    assert len(status.tags) == 1
    assert status.remotes["origin"] == "https://***@github.com/example/repo.git"

    # Dirty working tree blocks rewrite.
    (repo / "untracked.txt").write_text("dirty\n", encoding="utf-8")
    dirty_status = inspect_repository(repo)
    assert dirty_status.is_dirty
    with pytest.raises(DirtyWorkingTreeError):
        validate_for_rewrite(dirty_status)


def test_detached_head_and_shallow_clone_detection(
    make_repo: Callable[[str], Path], commit_file: Callable[..., str], tmp_path: Path
) -> None:
    repo = make_repo("upstream")
    first = commit_file(repo, "a.txt", "1\n", "First")
    commit_file(repo, "b.txt", "2\n", "Second")

    git(repo, "checkout", "--detach", first)
    detached_status = inspect_repository(repo)
    assert detached_status.is_detached
    assert detached_status.current_branch is None

    # Create a shallow clone via file:// URL.
    shallow = tmp_path / "shallow"
    git(tmp_path, "clone", "--depth", "1", f"file://{repo}", str(shallow))
    shallow_status = inspect_repository(shallow)
    assert shallow_status.is_shallow
    with pytest.raises(ShallowRepositoryError):
        validate_for_rewrite(shallow_status)


def test_select_local_refs_and_validation(
    make_repo: Callable[[str], Path], commit_file: Callable[..., str]
) -> None:
    repo = make_repo("refs")
    commit_file(repo, "a.txt", "1\n", "Init")
    git(repo, "checkout", "-b", "feature")
    commit_file(repo, "b.txt", "2\n", "Feature")
    git(repo, "tag", "v0.1")

    status = inspect_repository(repo)
    assert select_local_refs(status) == ["refs/heads/feature", "refs/heads/main"]
    assert "refs/tags/v0.1" in select_local_refs(status, include_tags=True)
    assert select_local_refs(status, ["main", "v0.1"]) == ["refs/heads/main", "refs/tags/v0.1"]

    with pytest.raises(RepositoryError):
        select_local_refs(status, ["nonexistent-branch"])

    assert validate_ref_name("main", repo) == "main"
    with pytest.raises(RepositoryError):
        validate_ref_name("--all", repo)


def test_sanitize_and_redact_urls() -> None:
    raw = "https://ghp_secret123:x-oauth-basic@github.com/owner/repo.git"
    assert "ghp_secret123" not in sanitize_url(raw)
    assert "ghp_secret123" not in redact_secrets(raw)
