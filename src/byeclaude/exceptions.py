"""Custom exceptions for ByeClaude."""

from __future__ import annotations


class ByeClaudeError(Exception):
    """Base exception for all ByeClaude errors."""


class GitError(ByeClaudeError):
    """Raised when a Git command fails."""

    def __init__(self, message: str, *, returncode: int | None = None) -> None:
        super().__init__(message)
        self.returncode = returncode


class GitNotFoundError(GitError):
    """Raised when the Git executable cannot be found on PATH."""


class RepositoryError(ByeClaudeError):
    """Raised when a target path is not a valid Git repository or ref."""


class DirtyWorkingTreeError(RepositoryError):
    """Raised when a destructive operation is attempted on a dirty working tree."""


class ShallowRepositoryError(RepositoryError):
    """Raised when a destructive operation is attempted on a shallow clone."""


class BackupError(ByeClaudeError):
    """Raised when creating a repository backup fails."""


class BackupVerificationError(BackupError):
    """Raised when verifying a repository backup fails."""


class RestoreError(ByeClaudeError):
    """Raised when restoring a repository from a backup fails."""


class RewriteError(ByeClaudeError):
    """Raised when rewriting Git history fails."""


class PublishError(ByeClaudeError):
    """Raised when publishing rewritten refs to a remote fails."""


class VerificationError(ByeClaudeError):
    """Raised when local or remote verification fails."""


class GitHubError(ByeClaudeError):
    """Raised when querying the GitHub API fails."""
