"""Flush GitHub's cached Contributors sidebar and statistics graph.

GitHub caches the repository homepage Contributors box separately from the
Git object database and REST ``/contributors`` endpoint. After rewriting and
force-pushing clean history, toggling the repository's default branch to a
temporary branch (carrying a fresh empty commit) and immediately back to the
original default branch forces GitHub to re-index the Contributors cache—
without leaving a junk commit on the main branch.

Authentication uses ``GITHUB_TOKEN`` / ``GH_TOKEN`` environment variables, or
falls back to ``gh auth token`` if the GitHub CLI is installed and logged in.
Tokens are never accepted as CLI arguments and never logged.
"""

from __future__ import annotations

import json
import os
import secrets
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from byeclaude import __version__
from byeclaude.exceptions import GitError, GitHubError
from byeclaude.git import redact_secrets, run_git
from byeclaude.github import get_env_token


@dataclass(frozen=True)
class RefreshResult:
    """Outcome of a GitHub Contributors cache refresh."""

    owner: str
    repo: str
    default_branch: str
    temp_branch: str
    stats_status_code: int | None
    details: str


def resolve_github_token(explicit_token: str | None = None) -> str | None:
    """Resolve a GitHub token from argument, env vars, or ``gh auth token``."""
    if explicit_token:
        return explicit_token
    env_token = get_env_token()
    if env_token:
        return env_token
    if shutil.which("gh"):
        try:
            proc = subprocess.run(
                ["gh", "auth", "token"],
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
            token = proc.stdout.strip()
            if proc.returncode == 0 and token:
                return token
        except (OSError, subprocess.SubprocessError):
            return None
    return None


def _github_api_request(
    method: str,
    url: str,
    token: str,
    *,
    payload: dict[str, object] | None = None,
    timeout: float = 20.0,
) -> tuple[int, str]:
    """Perform a GitHub REST API request using stdlib ``urllib``."""
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "User-Agent": f"byeclaude/{__version__}",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return int(resp.getcode()), resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise GitHubError(
            redact_secrets(f"GitHub API {method} {url} returned HTTP {exc.code}: {body[:300]}")
        ) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise GitHubError(redact_secrets(f"GitHub API request failed: {exc}")) from exc


def get_default_branch(owner: str, repo: str, token: str) -> str:
    """Return the repository's current default branch via GitHub REST API."""
    url = f"https://api.github.com/repos/{owner}/{repo}"
    _code, body = _github_api_request("GET", url, token)
    try:
        data = json.loads(body)
    except json.JSONDecodeError as exc:
        raise GitHubError("GitHub API returned invalid JSON for repository metadata.") from exc
    branch = data.get("default_branch")
    if not isinstance(branch, str) or not branch.strip():
        raise GitHubError("Could not determine default branch from GitHub API.")
    return branch.strip()


def set_default_branch(owner: str, repo: str, branch: str, token: str) -> None:
    """Set the repository's default branch via GitHub REST API."""
    url = f"https://api.github.com/repos/{owner}/{repo}"
    _github_api_request("PATCH", url, token, payload={"default_branch": branch})


def _warm_stats_endpoint(owner: str, repo: str, token: str) -> int | None:
    """Send a GET to ``/stats/contributors`` to kick off GitHub recalculation."""
    url = f"https://api.github.com/repos/{owner}/{repo}/stats/contributors"
    try:
        code, _body = _github_api_request("GET", url, token)
        return code
    except GitHubError:
        return None


def flush_contributors_cache(
    repo_root: Path,
    owner: str,
    repo: str,
    *,
    remote: str = "origin",
    token: str | None = None,
    settle_seconds: float = 2.0,
) -> RefreshResult:
    """Force GitHub to recalculate its Contributors sidebar cache.

    Pushes a temporary branch containing a fresh empty commit, temporarily
    switches the repository's default branch to it, switches straight back to
    the original default branch, and deletes the temporary branch—leaving the
    original branch history completely untouched.
    """
    resolved_token = resolve_github_token(token)
    if not resolved_token:
        raise GitHubError(
            "GitHub authentication is required to flush the Contributors cache. "
            "Either set GITHUB_TOKEN (with repo admin scope) in your environment "
            "or log in with GitHub CLI (`gh auth login`)."
        )

    default_branch = get_default_branch(owner, repo, resolved_token)
    temp_branch = f"byeclaude-refresh-{secrets.token_hex(4)}"
    temp_ref = f"refs/heads/{temp_branch}"
    base_ref = f"refs/heads/{default_branch}"

    # Verify the base branch exists locally before mutating anything.
    try:
        base_sha = run_git(["rev-parse", "--verify", base_ref], repo_root)
    except GitError as exc:
        raise GitHubError(
            f"Local branch {default_branch!r} not found; cannot create refresh branch."
        ) from exc

    # Create a commit object with the exact same tree and parent=base_sha (no checkout needed).
    # Reuse the base commit's author/committer identity so this works even when global
    # git user.name / user.email are not configured.
    tree_sha = run_git(["rev-parse", "--verify", f"{base_sha}^{{tree}}"], repo_root)
    ident_raw = run_git(["show", "-s", "--format=%an%x1f%ae%x1f%cn%x1f%ce", base_sha], repo_root)
    ident_parts = ident_raw.split("\x1f")
    commit_env = os.environ.copy()
    if len(ident_parts) == 4:
        an, ae, cn, ce = ident_parts
        commit_env.setdefault("GIT_AUTHOR_NAME", an or "byeclaude")
        commit_env.setdefault("GIT_AUTHOR_EMAIL", ae or "byeclaude@users.noreply.github.com")
        commit_env.setdefault("GIT_COMMITTER_NAME", cn or an or "byeclaude")
        commit_env.setdefault(
            "GIT_COMMITTER_EMAIL", ce or ae or "byeclaude@users.noreply.github.com"
        )
    else:
        commit_env.setdefault("GIT_AUTHOR_NAME", "byeclaude")
        commit_env.setdefault("GIT_AUTHOR_EMAIL", "byeclaude@users.noreply.github.com")
        commit_env.setdefault("GIT_COMMITTER_NAME", "byeclaude")
        commit_env.setdefault("GIT_COMMITTER_EMAIL", "byeclaude@users.noreply.github.com")
    refresh_sha = run_git(
        [
            "commit-tree",
            tree_sha,
            "-p",
            base_sha,
            "-m",
            "chore: refresh GitHub contributors cache",
        ],
        repo_root,
        env=commit_env,
    )
    run_git(["update-ref", temp_ref, refresh_sha], repo_root)

    pushed_temp = False
    switched = False
    try:
        run_git(["push", remote, f"{temp_ref}:{temp_ref}"], repo_root)
        pushed_temp = True

        set_default_branch(owner, repo, temp_branch, resolved_token)
        switched = True

        if settle_seconds > 0:
            time.sleep(settle_seconds)
    finally:
        # Always restore the original default branch and remove the temp branch.
        if switched:
            set_default_branch(owner, repo, default_branch, resolved_token)
        if pushed_temp:
            run_git(["push", remote, "--delete", temp_branch], repo_root, check=False)
        run_git(["update-ref", "-d", temp_ref], repo_root, check=False)

    stats_code = _warm_stats_endpoint(owner, repo, resolved_token)
    return RefreshResult(
        owner=owner,
        repo=repo,
        default_branch=default_branch,
        temp_branch=temp_branch,
        stats_status_code=stats_code,
        details=(
            f"Flushed GitHub Contributors cache for {owner}/{repo} by cycling "
            f"default branch via temporary branch '{temp_branch}' and back to "
            f"'{default_branch}' (no commit added to '{default_branch}')."
        ),
    )
