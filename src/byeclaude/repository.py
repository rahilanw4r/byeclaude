"""Repository validation, inspection, and safety guards."""

from __future__ import annotations

import platform
from pathlib import Path

from byeclaude.exceptions import (
    DirtyWorkingTreeError,
    GitError,
    RepositoryError,
    ShallowRepositoryError,
)
from byeclaude.git import get_git_version, redact_secrets, run_git
from byeclaude.models import RefInfo, RepositoryStatus


def sanitize_url(url: str) -> str:
    """Return a display-safe URL with any embedded userinfo credentials redacted."""
    return redact_secrets(url)


def resolve_repository(value: str) -> Path:
    """Validate that ``value`` is a local Git repository and return its root path."""
    candidate = Path(value).expanduser()
    if not candidate.exists() or not candidate.is_dir():
        raise RepositoryError(f"Repository path does not exist or is not a directory: {candidate}")

    resolved = candidate.resolve()
    try:
        toplevel = run_git(["rev-parse", "--show-toplevel"], resolved)
    except GitError as exc:
        raise RepositoryError(f"Not a valid Git repository: {resolved}") from exc
    return Path(toplevel).resolve()


def validate_ref_name(ref: str, repo: Path) -> str:
    """Validate a Git reference name using ``git check-ref-format``."""
    cleaned = ref.strip()
    if not cleaned or cleaned.startswith("-"):
        raise RepositoryError(f"Invalid Git ref name: {ref!r}")
    # Expand shorthand only when checked against repository refs.
    check = run_git(["check-ref-format", "--branch", cleaned], repo, check=False)
    if check:
        return cleaned
    # Allow full ref names like refs/heads/main or refs/tags/v1.0.
    try:
        run_git(["check-ref-format", cleaned], repo)
    except GitError as exc:
        raise RepositoryError(f"Invalid Git ref name: {ref!r}") from exc
    return cleaned


def _list_refs(repo: Path, prefix: str, ref_type: str) -> tuple[RefInfo, ...]:
    """List refs under ``prefix`` sorted by name."""
    raw = run_git(
        [
            "for-each-ref",
            "--format=%(refname)%09%(objectname)",
            prefix,
        ],
        repo,
    )
    refs: list[RefInfo] = []
    for line in raw.splitlines():
        if not line.strip():
            continue
        name, sep, sha = line.partition("\t")
        if sep and name and sha:
            # Skip symbolic remote HEAD entries such as refs/remotes/origin/HEAD.
            if ref_type == "remote_branch" and name.endswith("/HEAD"):
                continue
            refs.append(RefInfo(name=name, ref_type=ref_type, sha=sha))  # type: ignore[arg-type]
    return tuple(refs)


def _list_remotes(repo: Path) -> dict[str, str]:
    """Return mapping of remote name to sanitized fetch URL."""
    raw = run_git(["remote", "-v"], repo)
    remotes: dict[str, str] = {}
    for line in raw.splitlines():
        parts = line.split()
        if len(parts) >= 3 and parts[2] == "(fetch)":
            remotes[parts[0]] = sanitize_url(parts[1])
    return remotes


def _get_head_state(repo: Path) -> tuple[str | None, bool]:
    """Return ``(current_branch, is_detached)``."""
    raw = run_git(["symbolic-ref", "--quiet", "--short", "HEAD"], repo, check=False)
    if raw:
        return raw, False
    # Check whether HEAD exists at all (empty repository).
    head_sha = run_git(["rev-parse", "--verify", "--quiet", "HEAD"], repo, check=False)
    if head_sha:
        return None, True
    return None, False


def _get_dirty_files(repo: Path) -> tuple[str, ...]:
    """Return paths reported by ``git status --porcelain``."""
    raw = run_git(["status", "--porcelain"], repo, strip=False)
    return tuple(line.rstrip("\r\n") for line in raw.splitlines() if line.strip())


def _is_shallow(repo: Path) -> bool:
    """Return True if the repository is a shallow clone."""
    return run_git(["rev-parse", "--is-shallow-repository"], repo) == "true"


def _count_reachable_commits(repo: Path) -> int:
    """Count all reachable commits across all refs."""
    raw = run_git(["rev-list", "--all", "--count"], repo, check=False)
    try:
        return int(raw)
    except ValueError:
        return 0


def inspect_repository(repo: Path) -> RepositoryStatus:
    """Gather a complete read-only snapshot of ``repo``."""
    root = resolve_repository(str(repo))
    current_branch, is_detached = _get_head_state(root)
    dirty_files = _get_dirty_files(root)
    branches = _list_refs(root, "refs/heads", "branch")
    remote_branches = _list_refs(root, "refs/remotes", "remote_branch")
    tags = _list_refs(root, "refs/tags", "tag")
    remotes = _list_remotes(root)

    return RepositoryStatus(
        root=root,
        path=repo.expanduser().resolve(),
        current_branch=current_branch,
        is_detached=is_detached,
        is_shallow=_is_shallow(root),
        is_dirty=len(dirty_files) > 0,
        dirty_files=dirty_files,
        remotes=remotes,
        branches=branches,
        remote_branches=remote_branches,
        tags=tags,
        commit_count=_count_reachable_commits(root),
        git_version=get_git_version(root),
        python_version=platform.python_version(),
    )


def select_local_refs(
    status: RepositoryStatus,
    requested_refs: list[str] | None = None,
    *,
    include_tags: bool = False,
) -> list[str]:
    """Resolve the exact list of local refs in scope for an operation."""
    branch_map = {b.name: b.name for b in status.branches}
    short_branch_map = {b.name.removeprefix("refs/heads/"): b.name for b in status.branches}
    tag_map = {t.name: t.name for t in status.tags}
    short_tag_map = {t.name.removeprefix("refs/tags/"): t.name for t in status.tags}

    if not requested_refs:
        refs = [b.name for b in status.branches]
        if include_tags:
            refs.extend(t.name for t in status.tags)
        return refs

    selected: list[str] = []
    seen: set[str] = set()
    for raw_ref in requested_refs:
        candidate = raw_ref.strip()
        if candidate in branch_map:
            resolved = branch_map[candidate]
        elif candidate in short_branch_map:
            resolved = short_branch_map[candidate]
        elif candidate in tag_map:
            resolved = tag_map[candidate]
        elif candidate in short_tag_map:
            resolved = short_tag_map[candidate]
        else:
            raise RepositoryError(
                f"Local ref not found in repository: {raw_ref!r}. "
                "Specify an existing branch or tag name."
            )
        if resolved not in seen:
            selected.append(resolved)
            seen.add(resolved)
    return selected


def validate_for_rewrite(status: RepositoryStatus, *, allow_shallow: bool = False) -> None:
    """Block destructive history rewriting when repository state is unsafe."""
    if status.is_dirty:
        preview = ", ".join(status.dirty_files[:5])
        suffix = f" (+{len(status.dirty_files) - 5} more)" if len(status.dirty_files) > 5 else ""
        raise DirtyWorkingTreeError(
            "Working tree has uncommitted changes. Commit or stash your changes before "
            f"rewriting history. Dirty entries: {preview}{suffix}"
        )

    if status.is_shallow and not allow_shallow:
        raise ShallowRepositoryError(
            "Repository is a shallow clone with incomplete history. "
            "Run `git fetch --unshallow` before rewriting history."
        )
