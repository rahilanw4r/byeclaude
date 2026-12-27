"""Read-only Git history auditing for Claude co-author trailers."""

from __future__ import annotations

from pathlib import Path

from byeclaude.git import run_git_bytes
from byeclaude.matcher import find_claude_trailers
from byeclaude.models import AuditReport, CommitMatch
from byeclaude.repository import inspect_repository

_FORMAT = "%H%x1f%P%x1f%an%x1f%ae%x1f%aI%x1f%cn%x1f%ce%x1f%cI%x1f%B%x1e"


def scan_commits(repo: Path, refs: list[str] | None = None) -> tuple[int, list[CommitMatch]]:
    """Scan commits reachable from ``refs`` (or ``--all``) without modifying the repo.

    Returns ``(total_commits_scanned, matches)``.
    """
    args = ["log", f"--format={_FORMAT}"]
    if refs:
        args.extend(refs)
    else:
        args.append("--all")

    result = run_git_bytes(args, repo, check=False)
    # Empty repositories return non-zero from `git log` when no commits exist.
    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace").lower()
        if "does not have any commits yet" in stderr or "your current branch" in stderr:
            return 0, []
        from byeclaude.exceptions import GitError

        detail = result.stderr.decode("utf-8", errors="replace").strip() or "unknown Git error"
        raise GitError(f"Git command failed: {detail}", returncode=result.returncode)

    raw_output = result.stdout
    total = 0
    matches: list[CommitMatch] = []

    for raw_record in raw_output.split(b"\x1e"):
        record = raw_record.strip(b"\r\n")
        if not record:
            continue
        parts = record.split(b"\x1f", 8)
        if len(parts) != 9:
            continue
        total += 1
        sha = parts[0].decode("ascii", errors="replace").strip()
        parents_raw = parts[1].decode("ascii", errors="replace").strip()
        parents = tuple(parents_raw.split()) if parents_raw else ()
        author_name = parts[2].decode("utf-8", errors="replace")
        author_email = parts[3].decode("utf-8", errors="replace")
        author_date = parts[4].decode("utf-8", errors="replace")
        committer_name = parts[5].decode("utf-8", errors="replace")
        committer_email = parts[6].decode("utf-8", errors="replace")
        committer_date = parts[7].decode("utf-8", errors="replace")
        message = parts[8].decode("utf-8", errors="replace")

        trailers = find_claude_trailers(message)
        if trailers:
            stripped_lines = [line for line in message.splitlines() if line.strip()]
            subject = stripped_lines[0] if stripped_lines else "(empty message)"
            matches.append(
                CommitMatch(
                    sha=sha,
                    subject=subject,
                    trailers=tuple(trailers),
                    author_name=author_name,
                    author_email=author_email,
                    author_date=author_date,
                    committer_name=committer_name,
                    committer_email=committer_email,
                    committer_date=committer_date,
                    parents=parents,
                )
            )
    return total, matches


def audit_repository(repo: Path, refs: list[str] | None = None) -> AuditReport:
    """Perform a complete read-only audit of ``repo``."""
    status = inspect_repository(repo)
    effective_refs = tuple(refs) if refs else ("--all",)
    total, matches = scan_commits(status.root, refs)
    return AuditReport(
        repository=status,
        refs_scanned=effective_refs,
        total_commits_scanned=total,
        matches=tuple(matches),
    )
