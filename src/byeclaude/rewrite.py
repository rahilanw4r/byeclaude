"""Safe Git object-level history rewrite engine.

Uses ``git rev-list --topo-order --reverse``, ``git cat-file commit``,
``git hash-object -t commit -w --stdin``, and atomic ``git update-ref --stdin``
to rewrite only commits whose trailer block contains targeted Claude co-author
attribution (plus their descendants whose parent SHAs necessarily change).

Design guarantees:
- Zero shell interpolation or external rewrite scripts (works identically on
  Windows, macOS, and Linux).
- Preserves raw file trees, author identities, committer identities, timestamps,
  timezones, merge topology, and unrelated commit-message content byte-for-byte.
- Preserves non-UTF-8 commit message encodings losslessly.
- Drops ``gpgsig`` headers only on commits that are actually rewritten (since
  a cryptographic signature cannot remain valid after altering commit content).
- Leaves completely unaffected commits byte-for-byte untouched (same SHA).
- Creates and verifies a full Git bundle backup BEFORE any ref is mutated.
"""

from __future__ import annotations

from pathlib import Path

from byeclaude.audit import scan_commits
from byeclaude.backup import create_backup, default_backup_dir
from byeclaude.exceptions import GitError, RewriteError
from byeclaude.git import run_git, run_git_bytes
from byeclaude.matcher import strip_claude_trailers_bytes
from byeclaude.models import RefUpdate, RewritePlan, RewriteResult
from byeclaude.repository import inspect_repository, select_local_refs, validate_for_rewrite


def _split_commit_object(raw: bytes) -> tuple[list[tuple[bytes, bytes]], bytes]:
    """Parse a raw Git commit object into ``(headers, message_bytes)``.

    Multi-line headers (such as ``gpgsig``) are returned with their continuation
    lines preserved inside the header value.
    """
    header_part, sep, message = raw.partition(b"\n\n")
    if not sep:
        return _parse_headers(raw), b""
    return _parse_headers(header_part), message


def _parse_headers(header_part: bytes) -> list[tuple[bytes, bytes]]:
    """Parse raw Git commit headers preserving order and multiline values."""
    headers: list[tuple[bytes, bytes]] = []
    for line in header_part.split(b"\n"):
        if not line:
            continue
        if line.startswith(b" ") and headers:
            key, value = headers[-1]
            headers[-1] = (key, value + b"\n" + line)
        else:
            key, sep, value = line.partition(b" ")
            if sep:
                headers.append((key, value))
    return headers


def _serialize_commit_object(headers: list[tuple[bytes, bytes]], message: bytes) -> bytes:
    """Serialize headers and raw message back into a Git commit object payload."""
    header_lines = [key + b" " + value for key, value in headers]
    return b"\n".join(header_lines) + b"\n\n" + message


def plan_rewrite(
    repo: Path,
    requested_refs: list[str] | None = None,
    *,
    include_tags: bool = False,
    backup_dir: Path | None = None,
    include_publish: bool = False,
    remote: str | None = None,
) -> RewritePlan:
    """Build a read-only dry-run rewrite plan for ``repo``."""
    status = inspect_repository(repo)
    refs = select_local_refs(status, requested_refs, include_tags=include_tags)
    if not refs:
        return RewritePlan(
            repository=status,
            refs=(),
            total_commits_scanned=0,
            matches=(),
            backup_dir=(backup_dir or default_backup_dir(status.root)).expanduser().resolve(),
            include_publish=include_publish,
            remote=remote,
        )

    total, matches = scan_commits(status.root, refs)
    return RewritePlan(
        repository=status,
        refs=tuple(refs),
        total_commits_scanned=total,
        matches=tuple(matches),
        backup_dir=(backup_dir or default_backup_dir(status.root)).expanduser().resolve(),
        include_publish=include_publish,
        remote=remote,
    )


def _rewrite_commit_objects(repo: Path, refs: list[str]) -> tuple[dict[str, str], int]:
    """Rewrite matching commits and descendants reachable from ``refs``.

    Returns ``(sha_map, directly_modified_count)``.
    Does NOT update any refs.
    """
    rev_output = run_git(["rev-list", "--topo-order", "--reverse", *refs], repo)
    commits = [line.strip() for line in rev_output.splitlines() if line.strip()]

    sha_map: dict[str, str] = {}
    directly_modified = 0

    for old_sha in commits:
        raw_obj = run_git_bytes(["cat-file", "commit", old_sha], repo).stdout
        headers, message = _split_commit_object(raw_obj)

        new_message, removed = strip_claude_trailers_bytes(message)
        message_changed = bool(removed)

        new_headers: list[tuple[bytes, bytes]] = []
        parents_changed = False
        for key, value in headers:
            if key == b"parent":
                parent_sha = value.decode("ascii")
                mapped_parent = sha_map.get(parent_sha, parent_sha)
                if mapped_parent != parent_sha:
                    parents_changed = True
                new_headers.append((key, mapped_parent.encode("ascii")))
            else:
                new_headers.append((key, value))

        if not message_changed and not parents_changed:
            sha_map[old_sha] = old_sha
            continue

        if message_changed:
            directly_modified += 1

        # Signatures become invalid once message or parent SHAs change.
        filtered_headers = [
            (k, v) for k, v in new_headers if k not in (b"gpgsig", b"gpgsig-sha256")
        ]
        new_payload = _serialize_commit_object(filtered_headers, new_message)
        new_sha_bytes = run_git_bytes(
            ["hash-object", "-t", "commit", "-w", "--stdin"],
            repo,
            input_bytes=new_payload,
        ).stdout
        new_sha = new_sha_bytes.decode("ascii").strip()
        sha_map[old_sha] = new_sha

    return sha_map, directly_modified


def _rewrite_tag_object(repo: Path, old_tag_sha: str, sha_map: dict[str, str]) -> str:
    """Recreate an annotated tag object pointing at its rewritten target commit.

    Returns ``old_tag_sha`` unchanged if the target object was not rewritten.
    """
    raw_tag = run_git_bytes(["cat-file", "tag", old_tag_sha], repo).stdout
    header_part, sep, message = raw_tag.partition(b"\n\n")
    headers = _parse_headers(header_part) if sep else _parse_headers(raw_tag)

    target_changed = False
    new_headers: list[tuple[bytes, bytes]] = []
    for key, value in headers:
        if key == b"object":
            old_target = value.decode("ascii").strip()
            new_target = sha_map.get(old_target, old_target)
            if new_target != old_target:
                target_changed = True
            new_headers.append((key, new_target.encode("ascii")))
        else:
            new_headers.append((key, value))

    if not target_changed:
        return old_tag_sha

    # Strip trailing PGP signature block if present since target SHA changed.
    if b"-----BEGIN PGP SIGNATURE-----" in message:
        message = message.split(b"-----BEGIN PGP SIGNATURE-----", 1)[0]

    new_payload = _serialize_commit_object(new_headers, message)
    new_sha_bytes = run_git_bytes(
        ["hash-object", "-t", "tag", "-w", "--stdin"],
        repo,
        input_bytes=new_payload,
    ).stdout
    return new_sha_bytes.decode("ascii").strip()


def _resolve_ref_updates(
    repo: Path, refs: list[str], sha_map: dict[str, str]
) -> tuple[RefUpdate, ...]:
    """Compute ref updates for branches, lightweight tags, and annotated tags."""
    updates: list[RefUpdate] = []
    for ref in refs:
        old_sha = run_git(["rev-parse", "--verify", ref], repo)
        obj_type = run_git(["cat-file", "-t", old_sha], repo)
        if obj_type == "tag":
            new_sha = _rewrite_tag_object(repo, old_sha, sha_map)
        else:
            new_sha = sha_map.get(old_sha, old_sha)
        if new_sha != old_sha:
            updates.append(RefUpdate(ref=ref, old_sha=old_sha, new_sha=new_sha))
    return tuple(updates)


def _apply_ref_updates_atomic(repo: Path, updates: tuple[RefUpdate, ...]) -> None:
    """Apply ref updates atomically with old-SHA verification via ``git update-ref --stdin``."""
    if not updates:
        return
    commands = [f"update {u.ref} {u.new_sha} {u.old_sha}" for u in updates]
    payload = ("\n".join(commands) + "\n").encode("utf-8")
    try:
        run_git_bytes(["update-ref", "--stdin"], repo, input_bytes=payload)
    except GitError as exc:
        raise RewriteError(
            f"Failed to update refs atomically (repository backup is preserved): {exc}"
        ) from exc


def execute_rewrite(
    plan: RewritePlan,
    *,
    allow_shallow: bool = False,
) -> RewriteResult:
    """Execute a rewrite plan after validating repository state and creating a verified backup."""
    status = inspect_repository(plan.repository.root)
    validate_for_rewrite(status, allow_shallow=allow_shallow)

    if not plan.refs:
        raise RewriteError("No local refs selected for rewriting.")

    # Mandatory verified backup before any mutation.
    backup = create_backup(
        status.root,
        list(plan.refs),
        backup_dir=plan.backup_dir,
    )

    if not plan.matches:
        return RewriteResult(
            backup=backup,
            rewritten_commit_count=0,
            directly_modified_count=0,
            sha_map={},
            ref_updates=(),
            remaining_matches=(),
        )

    sha_map, directly_modified = _rewrite_commit_objects(status.root, list(plan.refs))
    updates = _resolve_ref_updates(status.root, list(plan.refs), sha_map)
    _apply_ref_updates_atomic(status.root, updates)

    # Also update detached HEAD if it pointed at a rewritten commit.
    if status.is_detached:
        head_sha = run_git(["rev-parse", "--verify", "HEAD"], status.root)
        mapped_head = sha_map.get(head_sha, head_sha)
        if mapped_head != head_sha:
            run_git(["update-ref", "--no-deref", "HEAD", mapped_head, head_sha], status.root)

    rewritten_count = sum(1 for old_sha, new_sha in sha_map.items() if old_sha != new_sha)
    _, remaining = scan_commits(status.root, list(plan.refs))

    return RewriteResult(
        backup=backup,
        rewritten_commit_count=rewritten_count,
        directly_modified_count=directly_modified,
        sha_map=sha_map,
        ref_updates=updates,
        remaining_matches=tuple(remaining),
    )
