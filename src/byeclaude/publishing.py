"""Safe, optional remote publication using ``--force-with-lease``."""

from __future__ import annotations

from pathlib import Path

from byeclaude.exceptions import GitError, PublishError, RepositoryError
from byeclaude.git import redact_secrets, run_git
from byeclaude.models import PublishPlan, PublishResult, RemoteRefComparison
from byeclaude.repository import inspect_repository, select_local_refs


def _list_remote_refs(repo: Path, remote: str) -> dict[str, str]:
    """Query live remote ref SHAs using ``git ls-remote`` without mutating local tracking refs."""
    try:
        raw = run_git(["ls-remote", "--heads", "--tags", remote], repo)
    except GitError as exc:
        raise PublishError(f"Could not inspect remote {remote!r}: {exc}") from exc

    remote_refs: dict[str, str] = {}
    for line in raw.splitlines():
        parts = line.split()
        if len(parts) == 2:
            sha, ref_name = parts
            # Ignore peeled tag entries like refs/tags/v1.0^{}.
            if not ref_name.endswith("^{}"):
                remote_refs[ref_name] = sha
    return remote_refs


def _tracking_ref_sha(repo: Path, remote: str, ref: str) -> str | None:
    """Return the local remote-tracking ref SHA if one exists."""
    if not ref.startswith("refs/heads/"):
        return None
    branch_name = ref.removeprefix("refs/heads/")
    tracking = f"refs/remotes/{remote}/{branch_name}"
    sha = run_git(["rev-parse", "--verify", "--quiet", tracking], repo, check=False)
    return sha or None


def plan_publish(
    repo: Path,
    remote: str = "origin",
    requested_refs: list[str] | None = None,
    *,
    include_tags: bool = False,
) -> PublishPlan:
    """Inspect remote state and build a safe publication plan."""
    status = inspect_repository(repo)
    if remote not in status.remotes:
        available = ", ".join(sorted(status.remotes)) or "none"
        raise RepositoryError(f"Remote {remote!r} does not exist. Configured remotes: {available}.")

    refs = select_local_refs(status, requested_refs, include_tags=include_tags)
    if not refs:
        raise PublishError("No local refs selected to publish.")

    remote_url = status.remotes[remote]
    live_remote_refs = _list_remote_refs(status.root, remote)

    comparisons: list[RemoteRefComparison] = []
    warnings: list[str] = []

    for ref in refs:
        local_sha = run_git(["rev-parse", "--verify", ref], status.root)
        remote_sha = live_remote_refs.get(ref)
        expected_sha = _tracking_ref_sha(status.root, remote, ref)

        # If a tracking ref exists and differs from the live remote SHA, the
        # remote changed since the last fetch.
        has_changed = (
            expected_sha is not None and remote_sha is not None and expected_sha != remote_sha
        )
        if has_changed and expected_sha is not None:
            remote_label = remote_sha[:12] if remote_sha else "none"
            warnings.append(
                f"Remote ref {ref} moved concurrently "
                f"(tracking {expected_sha[:12]}, remote {remote_label})."
            )

        comparisons.append(
            RemoteRefComparison(
                ref=ref,
                local_sha=local_sha,
                remote_sha=remote_sha,
                expected_remote_sha=remote_sha if expected_sha is None else expected_sha,
                has_remote_changed=has_changed,
            )
        )

    return PublishPlan(
        remote=remote,
        remote_url=remote_url,
        comparisons=tuple(comparisons),
        warnings=tuple(warnings),
    )


def publish_refs(
    plan: PublishPlan,
    repo: Path,
    *,
    allow_concurrent_update: bool = False,
) -> PublishResult:
    """Push selected refs to ``plan.remote`` using explicit ``--force-with-lease`` guards.

    Never deletes unrelated remote branches or tags.
    """
    status = inspect_repository(repo)

    changed = [c for c in plan.comparisons if c.has_remote_changed]
    if changed and not allow_concurrent_update:
        names = ", ".join(c.ref for c in changed)
        raise PublishError(
            f"Refusing to publish because remote refs changed concurrently: {names}. "
            "Fetch and inspect remote changes before retrying."
        )

    lease_args: list[str] = []
    refspecs: list[str] = []
    to_push: list[str] = []

    for comp in plan.comparisons:
        if comp.remote_sha == comp.local_sha:
            continue
        if comp.remote_sha is not None:
            expected = comp.expected_remote_sha or comp.remote_sha
            lease_args.append(f"--force-with-lease={comp.ref}:{expected}")
        refspecs.append(f"{comp.ref}:{comp.ref}")
        to_push.append(comp.ref)

    if not refspecs:
        return PublishResult(
            remote=plan.remote,
            remote_url=plan.remote_url,
            pushed_refs=(),
            warnings=("All selected refs are already up to date on the remote.",),
        )

    cmd = ["push", *lease_args, plan.remote, *refspecs]
    try:
        run_git(cmd, status.root)
    except GitError as exc:
        detail = redact_secrets(str(exc))
        lowered = detail.lower()
        if "stale info" in lowered or "rejected" in lowered and "fetch first" in lowered:
            raise PublishError(
                f"Push rejected by lease protection (remote changed concurrently): {detail}"
            ) from exc
        if "protected branch" in lowered:
            raise PublishError(f"Push rejected by branch protection policy: {detail}") from exc
        if "authentication" in lowered or "permission denied" in lowered or "403" in lowered:
            raise PublishError(
                f"Push failed due to authentication or permission error: {detail}"
            ) from exc
        raise PublishError(f"Failed to push refs to {plan.remote!r}: {detail}") from exc

    return PublishResult(
        remote=plan.remote,
        remote_url=plan.remote_url,
        pushed_refs=tuple(to_push),
        warnings=plan.warnings,
    )
