"""Data models used across ByeClaude."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

RefType = Literal["branch", "remote_branch", "tag", "head"]


@dataclass(frozen=True)
class TrailerMatch:
    """A single structured Claude co-author trailer matched in a commit message."""

    line_index: int
    raw_line: str
    display_name: str
    email: str


@dataclass(frozen=True)
class RefInfo:
    """A Git reference with its type and object ID."""

    name: str
    ref_type: RefType
    sha: str


@dataclass(frozen=True)
class CommitMatch:
    """A commit whose trailer block contains targeted Claude co-author attribution."""

    sha: str
    subject: str
    trailers: tuple[TrailerMatch, ...]
    author_name: str = ""
    author_email: str = ""
    author_date: str = ""
    committer_name: str = ""
    committer_email: str = ""
    committer_date: str = ""
    parents: tuple[str, ...] = ()

    @property
    def short_sha(self) -> str:
        """Return the 12-character abbreviated commit SHA."""
        return self.sha[:12]


@dataclass(frozen=True)
class RepositoryStatus:
    """Snapshot of a local Git repository's state before any operation."""

    root: Path
    path: Path
    current_branch: str | None
    is_detached: bool
    is_shallow: bool
    is_dirty: bool
    dirty_files: tuple[str, ...]
    remotes: dict[str, str]
    branches: tuple[RefInfo, ...]
    remote_branches: tuple[RefInfo, ...]
    tags: tuple[RefInfo, ...]
    commit_count: int
    git_version: str
    python_version: str


@dataclass(frozen=True)
class AuditReport:
    """Read-only audit report for a local Git repository."""

    repository: RepositoryStatus
    refs_scanned: tuple[str, ...]
    total_commits_scanned: int
    matches: tuple[CommitMatch, ...]
    author_matches: tuple[tuple[str, str, str], ...] = ()


@dataclass(frozen=True)
class BackupInfo:
    """Metadata describing a verified Git bundle backup."""

    bundle_path: Path
    metadata_path: Path
    created_at: str
    repository_root: Path
    refs: dict[str, str]
    commit_count: int
    size_bytes: int
    sha256: str


@dataclass(frozen=True)
class RefUpdate:
    """A planned or completed reference update from old_sha to new_sha."""

    ref: str
    old_sha: str
    new_sha: str


@dataclass(frozen=True)
class RewritePlan:
    """Summary of what a rewrite operation would change."""

    repository: RepositoryStatus
    refs: tuple[str, ...]
    total_commits_scanned: int
    matches: tuple[CommitMatch, ...]
    backup_dir: Path
    include_publish: bool = False
    remote: str | None = None
    author_matches: tuple[tuple[str, str, str], ...] = ()


@dataclass(frozen=True)
class RewriteResult:
    """Outcome of a completed local history rewrite."""

    backup: BackupInfo
    rewritten_commit_count: int
    directly_modified_count: int
    sha_map: dict[str, str]
    ref_updates: tuple[RefUpdate, ...]
    remaining_matches: tuple[CommitMatch, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class RemoteRefComparison:
    """Comparison between a local ref and its live state on a remote."""

    ref: str
    local_sha: str
    remote_sha: str | None
    expected_remote_sha: str | None
    has_remote_changed: bool


@dataclass(frozen=True)
class PublishPlan:
    """Summary of refs to publish to a remote with lease protection."""

    remote: str
    remote_url: str
    comparisons: tuple[RemoteRefComparison, ...]
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class PublishResult:
    """Outcome of publishing rewritten refs to a remote."""

    remote: str
    remote_url: str
    pushed_refs: tuple[str, ...]
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class LocalVerificationResult:
    """Result of verifying local Git history after rewriting."""

    repository_root: Path
    refs_scanned: tuple[str, ...]
    total_commits_scanned: int
    remaining_matches: tuple[CommitMatch, ...]

    @property
    def is_clean(self) -> bool:
        """Return True when no matching Claude co-author trailers remain."""
        return len(self.remaining_matches) == 0


GitHubStatsStatus = Literal[
    "clean",
    "claude_present",
    "computing",
    "unauthorized",
    "not_found",
    "error",
]


@dataclass(frozen=True)
class GitHubStatsResult:
    """Result of querying GitHub's contributor statistics API."""

    owner: str
    repo: str
    status: GitHubStatsStatus
    claude_present: bool | None
    contributors_count: int | None
    api_url: str
    details: str
    cache_warning: str = (
        "GitHub may cache or asynchronously recalculate contributor statistics. "
        "API status does not guarantee immediate updates to the website Contributors graph."
    )
