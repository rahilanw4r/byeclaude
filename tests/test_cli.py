"""CLI tests covering original trailer checks and end-to-end commands."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from typer.testing import CliRunner

from byeclaude import __version__
from byeclaude.cli import _CLAUDE_TRAILER, app

runner = CliRunner()


def test_version_is_defined() -> None:
    assert __version__ == "0.3.2"


def test_matches_claude_coauthor_trailer() -> None:
    message = "Fix parser\n\nCo-authored-by: Claude <noreply@anthropic.com>"
    assert _CLAUDE_TRAILER.search(message)


def test_matches_claude_code_display_name() -> None:
    message = "Fix parser\n\nCo-authored-by: Claude Code <noreply@anthropic.com>"
    assert _CLAUDE_TRAILER.search(message)


def test_is_case_insensitive() -> None:
    message = "co-authored-by: claude <noreply@anthropic.com>"
    assert _CLAUDE_TRAILER.search(message)


def test_does_not_match_plain_claude_mention() -> None:
    message = "Document how Claude Code was used in this project."
    assert not _CLAUDE_TRAILER.search(message)


def test_does_not_match_unrelated_coauthor() -> None:
    message = "Co-authored-by: Alice Example <alice@example.com>"
    assert not _CLAUDE_TRAILER.search(message)


def test_does_not_match_anthropic_substring_in_unrelated_domain() -> None:
    message = "Co-authored-by: Claude <claude@not-anthropic.com>"
    assert not _CLAUDE_TRAILER.search(message)


def test_cli_version_command_and_flag() -> None:
    r1 = runner.invoke(app, ["version"])
    assert r1.exit_code == 0
    assert __version__ in r1.output

    r2 = runner.invoke(app, ["--version"])
    assert r2.exit_code == 0
    assert __version__ in r2.output


def test_cli_audit_rewrite_verify_and_restore_flow(
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
    tmp_path: Path,
) -> None:
    repo = make_repo("cli-flow")
    commit_file(repo, "a.txt", "1\n", "Init")
    commit_file(
        repo,
        "b.txt",
        "2\n",
        "Add feature\n\nCo-authored-by: Claude <noreply@anthropic.com>\n",
    )
    backup_dir = tmp_path / "backups"

    audit_res = runner.invoke(app, ["audit", str(repo)])
    assert audit_res.exit_code == 0
    assert "Found 1 matching commit" in audit_res.output

    # Dry-run never mutates or creates backups.
    dry_res = runner.invoke(
        app, ["rewrite", str(repo), "--dry-run", "--backup-dir", str(backup_dir)]
    )
    assert dry_res.exit_code == 0
    assert "Dry run complete" in dry_res.output
    assert not backup_dir.exists()

    # Interactive cancellation (default N) leaves repo untouched.
    cancel_res = runner.invoke(
        app,
        ["rewrite", str(repo), "--backup-dir", str(backup_dir)],
        input="n\n",
    )
    assert cancel_res.exit_code == 0
    assert "Cancelled" in cancel_res.output

    # Confirmed rewrite removes the trailer and creates a verified backup.
    rw_res = runner.invoke(
        app,
        ["rewrite", str(repo), "--yes", "--backup-dir", str(backup_dir)],
    )
    assert rw_res.exit_code == 0
    assert "Rewrote 1 commit" in rw_res.output
    bundles = list(backup_dir.glob("*.bundle"))
    assert len(bundles) == 1

    verify_res = runner.invoke(app, ["verify", str(repo)])
    assert verify_res.exit_code == 0
    assert "Local history clean" in verify_res.output

    # Restore reproduces original matching commit.
    restore_res = runner.invoke(app, ["restore", str(bundles[0]), str(repo), "--yes"])
    assert restore_res.exit_code == 0
    assert "Restored" in restore_res.output

    audit_after = runner.invoke(app, ["audit", str(repo)])
    assert audit_after.exit_code == 0
    assert "Found 1 matching commit" in audit_after.output


def test_cli_audit_invalid_repo_exits_nonzero(tmp_path: Path) -> None:
    res = runner.invoke(app, ["audit", str(tmp_path / "missing")])
    assert res.exit_code == 1
    assert "Error:" in res.output


def test_cli_placeholder_prompts_for_real_repo(
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
) -> None:
    repo = make_repo("prompted-repo")
    commit_file(repo, "a.txt", "1\n", "Init")
    res = runner.invoke(app, ["audit", "owner/repo"], input=f"{repo}\n")
    assert res.exit_code == 0
    assert "placeholder" in res.output.lower()
    assert "No matching Claude co-author trailers found" in res.output


def test_cli_publish_dry_run_and_verify_github(
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
    tmp_path: Path,
) -> None:
    from unittest.mock import patch

    from tests.conftest import git

    from byeclaude.models import GitHubStatsResult

    bare = tmp_path / "remote.git"
    bare.mkdir()
    git(bare, "init", "--bare", "-b", "main")

    repo = make_repo("cli-pub")
    commit_file(repo, "a.txt", "1\n", "Init")
    git(repo, "remote", "add", "origin", str(bare))
    git(repo, "push", "-u", "origin", "main")

    dry = runner.invoke(app, ["publish", str(repo), "--dry-run"])
    assert dry.exit_code == 0
    assert "Dry run complete" in dry.output

    cancel = runner.invoke(app, ["publish", str(repo)], input="n\n")
    assert cancel.exit_code == 0
    assert "Cancelled" in cancel.output

    # Test verify --github with a GitHub-style remote URL (mocked API call).
    git(repo, "remote", "set-url", "origin", "https://github.com/example/byeclaude-test.git")
    fake_result = GitHubStatsResult(
        owner="example",
        repo="byeclaude-test",
        status="computing",
        claude_present=None,
        contributors_count=None,
        api_url="https://api.github.com/repos/example/byeclaude-test/stats/contributors",
        details="GitHub returned HTTP 202 (statistics are still being calculated).",
    )
    with (
        patch("byeclaude.cli.check_github_contributors_list", return_value=fake_result),
        patch("byeclaude.cli.check_github_contributors", return_value=fake_result),
    ):
        ver = runner.invoke(app, ["verify", str(repo), "--github"])
    assert ver.exit_code == 0
    assert "HTTP 202" in ver.output


def test_cli_prevent_and_primary_author_warning(
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
    tmp_path: Path,
) -> None:
    settings = tmp_path / ".claude" / "settings.json"
    st = runner.invoke(app, ["prevent", "--status", "--settings", str(settings)])
    assert st.exit_code == 0
    assert "not enabled" in st.output.lower()

    on = runner.invoke(app, ["prevent", "--settings", str(settings)])
    assert on.exit_code == 0
    assert "includeCoAuthoredBy: false" in on.output

    st2 = runner.invoke(app, ["prevent", "--status", "--settings", str(settings)])
    assert st2.exit_code == 0
    assert "enabled" in st2.output.lower()

    off = runner.invoke(app, ["prevent", "--undo", "--settings", str(settings)])
    assert off.exit_code == 0
    assert "Removed" in off.output

    repo = make_repo("primary-author")
    commit_file(
        repo,
        "a.txt",
        "1\n",
        "Direct commit",
        author_name="Claude",
        author_email="noreply@anthropic.com",
    )
    audit = runner.invoke(app, ["audit", str(repo)])
    assert audit.exit_code == 0
    assert "primary author" in audit.output.lower()


def test_cli_refresh_cancel_and_confirmed(
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
) -> None:
    from unittest.mock import patch

    from tests.conftest import git

    from byeclaude.refresh import RefreshResult

    repo = make_repo("cli-refresh")
    commit_file(repo, "a.txt", "1\n", "Init")
    git(repo, "remote", "add", "origin", "https://github.com/example/demo.git")

    cancelled = runner.invoke(app, ["refresh", str(repo)], input="n\n")
    assert cancelled.exit_code == 0
    assert "Cancelled" in cancelled.output

    fake = RefreshResult(
        owner="example",
        repo="demo",
        default_branch="main",
        temp_branch="byeclaude-refresh-1234",
        stats_status_code=202,
        details="Flushed GitHub Contributors cache for example/demo.",
    )
    with patch("byeclaude.cli.flush_contributors_cache", return_value=fake):
        ok = runner.invoke(app, ["refresh", str(repo), "--yes"])
    assert ok.exit_code == 0
    assert "Flushed" in ok.output
    assert "HTTP 202" in ok.output


def test_print_completion_summary_renders_panel() -> None:
    from io import StringIO

    from rich.console import Console

    from byeclaude.output import print_completion_summary

    buf = StringIO()
    c = Console(file=buf, force_terminal=False, width=100)
    print_completion_summary(
        c,
        target_name="rahilanw4r/demo",
        rewritten_count=3,
        pushed_count=2,
        refreshed=True,
        backup_path="/tmp/demo.bundle",
    )
    out = buf.getvalue()
    assert "All done!" in out
    assert "rahilanw4r/demo" in out
    assert "Commits rewritten: 3" in out
    assert "Refs pushed to GitHub: 2" in out
    assert "flushed" in out
