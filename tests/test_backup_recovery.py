"""Tests for backup creation, integrity verification, and full restore."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from tests.conftest import git

from byeclaude.audit import audit_repository
from byeclaude.backup import create_backup
from byeclaude.exceptions import BackupVerificationError, RestoreError
from byeclaude.recovery import restore_backup, verify_backup
from byeclaude.rewrite import execute_rewrite, plan_rewrite


def test_backup_and_restore_reproduces_original_history(
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
    tmp_path: Path,
) -> None:
    repo = make_repo("restore")
    commit_file(repo, "a.txt", "1\n", "Init")
    original_head = commit_file(
        repo,
        "b.txt",
        "2\n",
        "With Claude\n\nCo-authored-by: Claude <noreply@anthropic.com>\n",
    )
    backup_dir = tmp_path / "backups"

    plan = plan_rewrite(repo, backup_dir=backup_dir)
    result = execute_rewrite(plan)
    assert git(repo, "rev-parse", "HEAD") != original_head
    assert audit_repository(repo).matches == ()

    # Restore from the backup created before rewriting.
    restored = restore_backup(result.backup.bundle_path, repo)
    assert "refs/heads/main" in restored
    assert git(repo, "rev-parse", "HEAD") == original_head
    assert len(audit_repository(repo).matches) == 1


def test_corrupted_backup_is_rejected(
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
    tmp_path: Path,
) -> None:
    repo = make_repo("corrupt")
    commit_file(repo, "a.txt", "1\n", "Init")
    backup = create_backup(repo, backup_dir=tmp_path / "backups")

    # Tamper with bundle bytes.
    data = backup.bundle_path.read_bytes()
    backup.bundle_path.write_bytes(data + b"corrupted")

    with pytest.raises(BackupVerificationError):
        verify_backup(backup.bundle_path, repo)

    with pytest.raises(BackupVerificationError):
        restore_backup(backup.bundle_path, repo)


def test_restore_refuses_dirty_working_tree(
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
    tmp_path: Path,
) -> None:
    repo = make_repo("dirty-restore")
    commit_file(repo, "a.txt", "1\n", "Init")
    backup = create_backup(repo, backup_dir=tmp_path / "backups")

    (repo / "dirty.txt").write_text("uncommitted\n", encoding="utf-8")
    with pytest.raises(RestoreError):
        restore_backup(backup.bundle_path, repo)
