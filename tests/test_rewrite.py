"""Tests for safe Git object-level history rewriting."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from tests.conftest import git

from byeclaude.audit import audit_repository
from byeclaude.rewrite import execute_rewrite, plan_rewrite
from byeclaude.verification import verify_local_history


def test_rewrite_removes_only_claude_trailer_and_preserves_metadata(
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
    tmp_path: Path,
) -> None:
    repo = make_repo("rewrite")
    c1 = commit_file(
        repo,
        "a.txt",
        "alpha\n",
        "Initial commit",
        author_date="2025-01-01T10:00:00+00:00",
    )
    c2 = commit_file(
        repo,
        "b.txt",
        "beta\n",
        (
            "Add beta\n\n"
            "Notes about Claude Code stay.\n\n"
            "Co-authored-by: Bob Example <bob@example.com>\n"
            "Co-authored-by: Claude <noreply@anthropic.com>\n"
        ),
        author_name="Carol Dev",
        author_email="carol@example.com",
        author_date="2025-01-02T12:30:00+00:00",
        committer_date="2025-01-02T13:00:00+00:00",
    )
    commit_file(
        repo,
        "c.txt",
        "gamma\n",
        "Add gamma",
        author_date="2025-01-03T15:00:00+00:00",
    )

    old_tree_c3 = git(repo, "rev-parse", "HEAD^{tree}")
    orig_author = git(repo, "show", "-s", "--format=%an <%ae>", c2)
    orig_author_date = git(repo, "show", "-s", "--format=%aI", c2)
    orig_committer_date = git(repo, "show", "-s", "--format=%cI", c2)
    backup_dir = tmp_path / "backups"

    plan = plan_rewrite(repo, backup_dir=backup_dir)
    assert len(plan.matches) == 1
    assert plan.matches[0].sha == c2

    result = execute_rewrite(plan)
    assert result.backup.bundle_path.exists()
    assert result.directly_modified_count == 1
    assert result.rewritten_commit_count == 2  # c2 and descendant c3
    assert result.sha_map[c1] == c1  # unaffected root commit keeps identical SHA
    assert not result.remaining_matches

    # File tree is completely identical.
    assert git(repo, "rev-parse", "HEAD^{tree}") == old_tree_c3

    # Rewritten c2 preserves author, dates, prose, and unrelated trailer verbatim.
    new_c2 = result.sha_map[c2]
    assert git(repo, "show", "-s", "--format=%an <%ae>", new_c2) == orig_author
    assert git(repo, "show", "-s", "--format=%aI", new_c2) == orig_author_date
    assert git(repo, "show", "-s", "--format=%cI", new_c2) == orig_committer_date
    body = git(repo, "show", "-s", "--format=%B", new_c2)
    assert "Notes about Claude Code stay." in body
    assert "Co-authored-by: Bob Example <bob@example.com>" in body
    assert "noreply@anthropic.com" not in body

    verification = verify_local_history(repo)
    assert verification.is_clean


def test_rewrite_preserves_merge_topology_and_multiple_branches(
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
    tmp_path: Path,
) -> None:
    repo = make_repo("merge")
    commit_file(repo, "base.txt", "base\n", "Base commit")

    git(repo, "checkout", "-b", "feature")
    commit_file(
        repo,
        "feature.txt",
        "feat\n",
        "Feature work\n\nCo-authored-by: Claude Code <noreply@anthropic.com>\n",
    )

    git(repo, "checkout", "main")
    commit_file(repo, "main.txt", "main\n", "Main work")
    git(repo, "merge", "--no-ff", "feature", "-m", "Merge feature")

    old_tree = git(repo, "rev-parse", "HEAD^{tree}")
    backup_dir = tmp_path / "backups"

    plan = plan_rewrite(repo, backup_dir=backup_dir)
    assert len(plan.matches) == 1
    result = execute_rewrite(plan)
    assert not result.remaining_matches
    assert git(repo, "rev-parse", "HEAD^{tree}") == old_tree

    # Merge commit still has exactly two parents.
    parents = git(repo, "show", "-s", "--format=%P", "HEAD").split()
    assert len(parents) == 2

    # Both main and feature are clean.
    report = audit_repository(repo)
    assert report.matches == ()


def test_rewrite_noop_when_no_matches(
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
    tmp_path: Path,
) -> None:
    repo = make_repo("clean")
    original = commit_file(repo, "a.txt", "hello\n", "Clean commit")
    plan = plan_rewrite(repo, backup_dir=tmp_path / "backups")
    assert plan.matches == ()

    result = execute_rewrite(plan)
    assert result.rewritten_commit_count == 0
    assert result.ref_updates == ()
    assert git(repo, "rev-parse", "HEAD") == original
