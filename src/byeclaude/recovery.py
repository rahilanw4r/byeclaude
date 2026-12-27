"""Backup integrity verification and repository restoration."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from byeclaude.backup import compute_sha256
from byeclaude.exceptions import BackupVerificationError, GitError, RestoreError
from byeclaude.git import run_git, run_git_bytes
from byeclaude.repository import inspect_repository


def _metadata_path_for(bundle_path: Path) -> Path:
    """Return the expected metadata JSON path alongside ``bundle_path``."""
    return bundle_path.with_suffix(".json")


def verify_backup(bundle_path: Path, repo: Path | None = None) -> dict[str, Any]:
    """Verify backup exists, matches its SHA-256, and passes ``git bundle verify``."""
    resolved = bundle_path.expanduser().resolve()
    if not resolved.exists() or not resolved.is_file():
        raise BackupVerificationError(f"Backup bundle not found: {resolved}")
    if resolved.stat().st_size == 0:
        raise BackupVerificationError(f"Backup bundle is empty: {resolved}")

    metadata: dict[str, Any] = {}
    meta_path = _metadata_path_for(resolved)
    if meta_path.exists():
        try:
            loaded = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise BackupVerificationError(
                f"Could not read backup metadata {meta_path}: {exc}"
            ) from exc
        if not isinstance(loaded, dict):
            raise BackupVerificationError(f"Invalid backup metadata structure in {meta_path}")
        metadata = loaded

        expected_sha = metadata.get("sha256")
        if isinstance(expected_sha, str) and expected_sha:
            actual_sha = compute_sha256(resolved)
            if actual_sha != expected_sha:
                raise BackupVerificationError(
                    f"Backup bundle checksum mismatch: expected {expected_sha}, got {actual_sha}."
                )

    work_dir = repo.resolve() if repo is not None else resolved.parent
    try:
        run_git(["bundle", "verify", str(resolved)], work_dir)
    except GitError as exc:
        raise BackupVerificationError(f"Git bundle verification failed: {exc}") from exc

    return metadata


def restore_backup(
    bundle_path: Path,
    repo: Path,
    *,
    allow_dirty: bool = False,
) -> list[str]:
    """Restore refs in ``repo`` from a verified Git bundle backup.

    Returns the list of restored ref names.
    """
    resolved_bundle = bundle_path.expanduser().resolve()
    status = inspect_repository(repo)
    if status.is_dirty and not allow_dirty:
        raise RestoreError(
            "Working tree has uncommitted changes. Commit or stash them before restoring."
        )

    metadata = verify_backup(resolved_bundle, status.root)

    # Read all refs inside the bundle.
    heads_raw = run_git(["bundle", "list-heads", str(resolved_bundle)], status.root)
    bundle_refs: dict[str, str] = {}
    for line in heads_raw.splitlines():
        parts = line.split()
        if len(parts) == 2:
            sha, ref_name = parts
            if ref_name.startswith(("refs/heads/", "refs/tags/")):
                bundle_refs[ref_name] = sha

    # Prefer exact refs recorded in metadata when present.
    recorded_refs = metadata.get("refs")
    if isinstance(recorded_refs, dict) and recorded_refs:
        target_refs = {
            str(ref): str(sha)
            for ref, sha in recorded_refs.items()
            if str(ref).startswith(("refs/heads/", "refs/tags/"))
        }
    else:
        target_refs = bundle_refs

    if not target_refs:
        raise RestoreError(f"No restorable refs found in backup bundle: {resolved_bundle}")

    # Fetch objects into a temporary ref namespace so Git does not reject
    # updating the currently checked-out branch during fetch.
    temp_prefix = "refs/byeclaude-restore/"
    refspecs = [f"+{ref}:{temp_prefix}{ref}" for ref in sorted(target_refs)]
    try:
        run_git(["fetch", str(resolved_bundle), *refspecs], status.root)
    except GitError as exc:
        raise RestoreError(f"Failed to fetch objects from bundle: {exc}") from exc

    # Atomically point every target ref to the exact SHA recorded in the backup
    # and clean up temporary restore refs.
    update_lines = [f"update {ref} {sha}" for ref, sha in sorted(target_refs.items())]
    update_lines.extend(f"delete {temp_prefix}{ref}" for ref in sorted(target_refs))
    stdin_bytes = ("\n".join(update_lines) + "\n").encode("utf-8")
    try:
        run_git_bytes(["update-ref", "--stdin"], status.root, input_bytes=stdin_bytes)
    except GitError as exc:
        raise RestoreError(f"Failed to finalize restored ref updates: {exc}") from exc

    # Keep the working tree/index consistent with HEAD if HEAD is on a restored branch.
    if status.current_branch:
        run_git(["reset", "--hard", "HEAD"], status.root, check=False)

    return sorted(target_refs)
