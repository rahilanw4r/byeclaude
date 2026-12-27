"""Target resolution supporting both local Git paths and GitHub ``OWNER/REPO`` shorthand."""

from __future__ import annotations

import re
import shutil
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from byeclaude.exceptions import GitError, RepositoryError
from byeclaude.git import redact_secrets, run_git
from byeclaude.github import parse_github_repo_from_remote
from byeclaude.repository import resolve_repository

# Strict GitHub OWNER/REPO syntax (no shell metacharacters, traversal, or URLs).
_OWNER_REPO_RE = re.compile(
    r"^(?P<owner>[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)"
    r"/(?P<repo>[A-Za-z0-9._-]+)$"
)

# Common documentation placeholder names users sometimes copy-paste literally.
_PLACEHOLDER_OWNERS = frozenset({"owner", "username", "user", "you", "your-username", "org"})
_PLACEHOLDER_REPOS = frozenset({"repo", "repo-name", "repository", "my-repo", "your-repo"})


@dataclass(frozen=True)
class ResolvedTarget:
    """A resolved local repository path ready for inspection or rewriting."""

    root: Path
    display_name: str
    is_temporary: bool
    github_slug: tuple[str, str] | None = None


def parse_owner_repo(value: str) -> tuple[str, str] | None:
    """Return ``(owner, repo)`` for ``OWNER/REPO`` shorthand or a full GitHub URL.

    Returns ``None`` if ``value`` is a local filesystem path or does not match a
    valid GitHub target. Rejects traversal segments such as ``.`` or ``..``.
    """
    cleaned = value.strip()
    # If it already exists locally, treat it as a local path rather than GitHub shorthand.
    if Path(cleaned).expanduser().exists():
        return None
    if cleaned.startswith((".", "/", "~")) or "\\" in cleaned:
        return None

    # Accept full GitHub HTTPS or SSH URLs directly.
    from_url = parse_github_repo_from_remote(cleaned)
    if from_url is not None:
        return from_url

    match = _OWNER_REPO_RE.match(cleaned)
    if not match:
        return None
    owner = match.group("owner")
    repo = match.group("repo")
    if repo in (".", "..") or repo.endswith(".git"):
        repo = repo.removesuffix(".git")
        if not repo or repo in (".", ".."):
            return None
    return owner, repo


def is_placeholder_target(value: str) -> bool:
    """Return True when ``value`` looks like a copy-pasted example placeholder."""
    slug = parse_owner_repo(value)
    if slug is None:
        return False
    owner, repo = slug
    return owner.lower() in _PLACEHOLDER_OWNERS and repo.lower() in _PLACEHOLDER_REPOS


def _clone_github_repo(owner: str, repo: str, destination: Path) -> Path:
    """Clone ``https://github.com/<owner>/<repo>.git`` into ``destination``."""
    url = f"https://github.com/{owner}/{repo}.git"
    try:
        run_git(["clone", "--no-single-branch", url, str(destination)], destination.parent)
    except GitError as exc:
        detail = redact_secrets(str(exc))
        raise RepositoryError(
            f"Could not clone GitHub repository {owner}/{repo}: {detail}"
        ) from exc
    return resolve_repository(str(destination))


@contextmanager
def open_target(target: str) -> Iterator[ResolvedTarget]:
    """Open a local repository path or a temporary clone of ``OWNER/REPO``.

    Temporary clones are automatically removed when the context exits.
    """
    slug = parse_owner_repo(target)
    if slug is None:
        root = resolve_repository(target)
        yield ResolvedTarget(root=root, display_name=str(root), is_temporary=False)
        return

    owner, repo = slug
    temp_dir = Path(tempfile.mkdtemp(prefix=f"byeclaude-{owner}-{repo}-"))
    clone_path = temp_dir / repo
    try:
        root = _clone_github_repo(owner, repo, clone_path)
        yield ResolvedTarget(
            root=root,
            display_name=f"{owner}/{repo}",
            is_temporary=True,
            github_slug=(owner, repo),
        )
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
