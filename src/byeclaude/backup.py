"""Verified Git bundle backup creation."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from byeclaude import __version__
from byeclaude.exceptions import BackupError, BackupVerificationError, GitError
from byeclaude.git import run_git
from byeclaude.models import BackupInfo


def default_backup_dir(repo_root: Path) -> Path:
    """Return the default backup directory outside the repository working tree."""
    return Path.home() / ".byeclaude" / "backups" / repo_root.name


def compute_sha256(path: Path) -> str:
    """Compute the SHA-256 hex digest of ``path``."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_ref_shas(repo: Path, refs: list[str]) -> dict[str, str]:
    """Return mapping of each ref name to its current SHA."""
    mapping: dict[str, str] = {}
    for ref in refs:
        sha = run_git(["rev-parse", "--verify", ref], repo)
        mapping[ref] = sha
    return mapping


def _unique_backup_stem(backup_dir: Path, repo_name: str) -> str:
    """Generate a unique timestamped filename stem for a backup bundle."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    base = f"{repo_name}-{stamp}"
    candidate = base
    counter = 1
    while (backup_dir / f"{candidate}.bundle").exists() or (
        backup_dir / f"{candidate}.json"
    ).exists():
        candidate = f"{base}-{counter}"
        counter += 1
    return candidate


def create_backup(
    repo: Path,
    refs: list[str] | None = None,
    *,
    backup_dir: Path | None = None,
) -> BackupInfo:
    """Create and verify a complete Git bundle backup before rewriting history.

    Always backs up all refs with ``--all`` so recovery can restore the entire
    repository state, and records the selected ``refs`` snapshot in metadata.
    Never deletes backups automatically.
    """
    target_dir = (backup_dir or default_backup_dir(repo)).expanduser().resolve()
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise BackupError(f"Could not create backup directory {target_dir}: {exc}") from exc

    stem = _unique_backup_stem(target_dir, repo.name)
    bundle_path = target_dir / f"{stem}.bundle"
    metadata_path = target_dir / f"{stem}.json"

    try:
        run_git(["bundle", "create", str(bundle_path), "--all"], repo)
    except GitError as exc:
        raise BackupError(f"Failed to create Git bundle backup: {exc}") from exc

    if not bundle_path.exists() or bundle_path.stat().st_size == 0:
        raise BackupVerificationError(f"Backup bundle was not created or is empty: {bundle_path}")

    try:
        run_git(["bundle", "verify", str(bundle_path)], repo)
    except GitError as exc:
        raise BackupVerificationError(
            f"Backup bundle failed integrity verification: {exc}"
        ) from exc

    # Capture every local ref in metadata so restore can reproduce exact pre-rewrite state.
    all_local_raw = run_git(
        ["for-each-ref", "--format=%(refname)%09%(objectname)", "refs/heads", "refs/tags"],
        repo,
    )
    recorded_refs: dict[str, str] = {}
    for line in all_local_raw.splitlines():
        name, sep, sha = line.partition("\t")
        if sep and name and sha:
            recorded_refs[name] = sha

    if refs:
        for ref, sha in _resolve_ref_shas(repo, refs).items():
            recorded_refs[ref] = sha

    commit_count_raw = run_git(["rev-list", "--all", "--count"], repo, check=False)
    try:
        commit_count = int(commit_count_raw)
    except ValueError:
        commit_count = 0

    created_at = datetime.now(timezone.utc).isoformat()
    size_bytes = bundle_path.stat().st_size
    sha256 = compute_sha256(bundle_path)

    metadata = {
        "byeclaude_version": __version__,
        "created_at": created_at,
        "repository_root": str(repo),
        "bundle_file": bundle_path.name,
        "size_bytes": size_bytes,
        "sha256": sha256,
        "commit_count": commit_count,
        "refs": recorded_refs,
    }
    try:
        metadata_path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n", "utf-8")
    except OSError as exc:
        raise BackupError(f"Failed to write backup metadata {metadata_path}: {exc}") from exc

    return BackupInfo(
        bundle_path=bundle_path,
        metadata_path=metadata_path,
        created_at=created_at,
        repository_root=repo,
        refs=recorded_refs,
        commit_count=commit_count,
        size_bytes=size_bytes,
        sha256=sha256,
    )
