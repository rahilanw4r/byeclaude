"""Local history verification helpers."""

from __future__ import annotations

from pathlib import Path

from byeclaude.audit import scan_commits
from byeclaude.models import LocalVerificationResult
from byeclaude.repository import inspect_repository


def verify_local_history(
    repo: Path,
    refs: list[str] | None = None,
) -> LocalVerificationResult:
    """Verify whether reachable commits in ``repo`` contain targeted Claude co-author trailers."""
    status = inspect_repository(repo)
    effective_refs = tuple(refs) if refs else ("--all",)
    total, remaining = scan_commits(status.root, refs)
    return LocalVerificationResult(
        repository_root=status.root,
        refs_scanned=effective_refs,
        total_commits_scanned=total,
        remaining_matches=tuple(remaining),
    )
