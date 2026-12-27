"""Tests for lease-protected remote publication."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from tests.conftest import git

from byeclaude.exceptions import PublishError, RepositoryError
from byeclaude.publishing import plan_publish, publish_refs
from byeclaude.rewrite import execute_rewrite, plan_rewrite


def _setup_remote_and_clone(
    tmp_path: Path,
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
) -> tuple[Path, Path, Path]:
    bare = tmp_path / "remote.git"
    bare.mkdir()
    git(bare, "init", "--bare", "-b", "main")

    seed = make_repo("seed")
    commit_file(seed, "a.txt", "1\n", "Initial commit")
    commit_file(
        seed,
        "b.txt",
        "2\n",
        "With Claude\n\nCo-authored-by: Claude <noreply@anthropic.com>\n",
    )
    git(seed, "remote", "add", "origin", str(bare))
    git(seed, "push", "-u", "origin", "main")

    work = tmp_path / "work"
    git(tmp_path, "clone", str(bare), str(work))
    git(work, "config", "user.name", "Alice Example")
    git(work, "config", "user.email", "alice@example.com")
    return bare, seed, work


def test_publish_rewritten_history_with_lease_protection(
    tmp_path: Path,
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
) -> None:
    bare, _seed, work = _setup_remote_and_clone(tmp_path, make_repo, commit_file)

    rewrite_plan = plan_rewrite(work, backup_dir=tmp_path / "backups")
    rewrite_result = execute_rewrite(rewrite_plan)
    assert rewrite_result.rewritten_commit_count == 1

    pub_plan = plan_publish(work, remote="origin")
    assert len(pub_plan.comparisons) == 1
    assert not pub_plan.comparisons[0].has_remote_changed

    pub_result = publish_refs(pub_plan, work)
    assert pub_result.pushed_refs == ("refs/heads/main",)
    assert git(bare, "rev-parse", "refs/heads/main") == git(work, "rev-parse", "refs/heads/main")


def test_publish_blocks_concurrent_remote_changes(
    tmp_path: Path,
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
) -> None:
    _bare, seed, work = _setup_remote_and_clone(tmp_path, make_repo, commit_file)

    # Rewrite locally in `work`.
    rewrite_plan = plan_rewrite(work, backup_dir=tmp_path / "backups")
    execute_rewrite(rewrite_plan)

    # Simulate another collaborator pushing to `origin/main` concurrently.
    commit_file(seed, "concurrent.txt", "collab\n", "Collaborator commit")
    git(seed, "push", "origin", "main")

    pub_plan = plan_publish(work, remote="origin")
    assert pub_plan.comparisons[0].has_remote_changed
    with pytest.raises(PublishError, match="changed concurrently"):
        publish_refs(pub_plan, work)


def test_publish_rejects_missing_remote(
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
) -> None:
    repo = make_repo("no-remote")
    commit_file(repo, "a.txt", "1\n", "Init")
    with pytest.raises(RepositoryError, match="does not exist"):
        plan_publish(repo, remote="upstream")
