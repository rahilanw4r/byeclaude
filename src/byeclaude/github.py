"""GitHub contributor statistics API client.

Uses only the Python standard library (``urllib``) and reads optional
authentication tokens from ``GITHUB_TOKEN`` or ``GH_TOKEN`` environment
variables. Tokens are never accepted as CLI arguments and never logged.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request

from byeclaude import __version__
from byeclaude.models import GitHubStatsResult

_GITHUB_HTTPS_RE = re.compile(
    r"^https?://(?:[^@/]+@)?github\.com/(?P<owner>[^/\s]+)/(?P<repo>[^/\s]+?)(?:\.git)?/?$",
    re.IGNORECASE,
)
_GITHUB_SSH_RE = re.compile(
    r"^(?:ssh://)?git@github\.com[:/](?P<owner>[^/\s]+)/(?P<repo>[^/\s]+?)(?:\.git)?/?$",
    re.IGNORECASE,
)


def parse_github_repo_from_remote(url: str) -> tuple[str, str] | None:
    """Extract ``(owner, repo)`` from a GitHub HTTPS or SSH remote URL."""
    cleaned = url.strip()
    match = _GITHUB_HTTPS_RE.match(cleaned) or _GITHUB_SSH_RE.match(cleaned)
    if not match:
        return None
    owner = match.group("owner")
    repo = match.group("repo")
    return owner, repo


def get_env_token() -> str | None:
    """Read an optional GitHub token from standard environment variables."""
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or None


def check_github_contributors(
    owner: str,
    repo: str,
    *,
    token: str | None = None,
    timeout: float = 15.0,
) -> GitHubStatsResult:
    """Query GitHub's contributor statistics endpoint and report its honest state.

    Important: HTTP 202 means GitHub is still asynchronously computing stats.
    That is reported as ``status="computing"``, never as clean.
    """
    api_url = f"https://api.github.com/repos/{owner}/{repo}/stats/contributors"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"byeclaude/{__version__}",
    }
    effective_token = token if token is not None else get_env_token()
    if effective_token:
        headers["Authorization"] = f"Bearer {effective_token}"

    request = urllib.request.Request(api_url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            code = response.getcode()
            body = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return GitHubStatsResult(
                owner=owner,
                repo=repo,
                status="unauthorized",
                claude_present=None,
                contributors_count=None,
                api_url=api_url,
                details=(
                    f"GitHub API returned HTTP {exc.code}. Set GITHUB_TOKEN or GH_TOKEN "
                    "in your environment for private repositories or higher rate limits."
                ),
            )
        if exc.code == 404:
            return GitHubStatsResult(
                owner=owner,
                repo=repo,
                status="not_found",
                claude_present=None,
                contributors_count=None,
                api_url=api_url,
                details="Repository not found or inaccessible (HTTP 404).",
            )
        return GitHubStatsResult(
            owner=owner,
            repo=repo,
            status="error",
            claude_present=None,
            contributors_count=None,
            api_url=api_url,
            details=f"GitHub API returned HTTP {exc.code}.",
        )
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return GitHubStatsResult(
            owner=owner,
            repo=repo,
            status="error",
            claude_present=None,
            contributors_count=None,
            api_url=api_url,
            details=f"Could not reach GitHub API: {exc}",
        )

    if code == 202:
        return GitHubStatsResult(
            owner=owner,
            repo=repo,
            status="computing",
            claude_present=None,
            contributors_count=None,
            api_url=api_url,
            details=(
                "GitHub returned HTTP 202 (statistics are still being calculated). "
                "Re-run verification later; this does NOT confirm removal yet."
            ),
        )

    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return GitHubStatsResult(
            owner=owner,
            repo=repo,
            status="error",
            claude_present=None,
            contributors_count=None,
            api_url=api_url,
            details="GitHub API returned invalid JSON.",
        )

    if not isinstance(payload, list):
        return GitHubStatsResult(
            owner=owner,
            repo=repo,
            status="error",
            claude_present=None,
            contributors_count=None,
            api_url=api_url,
            details="Unexpected GitHub API response format.",
        )

    claude_logins: list[str] = []
    for entry in payload:
        if not isinstance(entry, dict):
            continue
        author = entry.get("author")
        if isinstance(author, dict):
            login = str(author.get("login", "")).strip()
            if login.lower() == "claude":
                claude_logins.append(login)

    if claude_logins:
        return GitHubStatsResult(
            owner=owner,
            repo=repo,
            status="claude_present",
            claude_present=True,
            contributors_count=len(payload),
            api_url=api_url,
            details=(
                "GitHub contributor statistics API still lists 'claude' "
                f"among {len(payload)} contributor(s)."
            ),
        )

    return GitHubStatsResult(
        owner=owner,
        repo=repo,
        status="clean",
        claude_present=False,
        contributors_count=len(payload),
        api_url=api_url,
        details=(
            f"GitHub contributor statistics API does not list 'claude' "
            f"among {len(payload)} contributor(s)."
        ),
    )


def check_github_contributors_list(
    owner: str,
    repo: str,
    *,
    token: str | None = None,
    timeout: float = 15.0,
) -> GitHubStatsResult:
    """Query GitHub's REST ``/contributors`` endpoint (separate cache from ``/stats``)."""
    api_url = f"https://api.github.com/repos/{owner}/{repo}/contributors?per_page=100"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"byeclaude/{__version__}",
    }
    effective_token = token if token is not None else get_env_token()
    if effective_token:
        headers["Authorization"] = f"Bearer {effective_token}"

    request = urllib.request.Request(api_url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return GitHubStatsResult(
                owner=owner,
                repo=repo,
                status="unauthorized",
                claude_present=None,
                contributors_count=None,
                api_url=api_url,
                details=f"GitHub /contributors API returned HTTP {exc.code}.",
            )
        if exc.code == 404:
            return GitHubStatsResult(
                owner=owner,
                repo=repo,
                status="not_found",
                claude_present=None,
                contributors_count=None,
                api_url=api_url,
                details="Repository not found or inaccessible (HTTP 404).",
            )
        return GitHubStatsResult(
            owner=owner,
            repo=repo,
            status="error",
            claude_present=None,
            contributors_count=None,
            api_url=api_url,
            details=f"GitHub /contributors API returned HTTP {exc.code}.",
        )
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return GitHubStatsResult(
            owner=owner,
            repo=repo,
            status="error",
            claude_present=None,
            contributors_count=None,
            api_url=api_url,
            details=f"Could not reach GitHub /contributors API: {exc}",
        )

    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return GitHubStatsResult(
            owner=owner,
            repo=repo,
            status="error",
            claude_present=None,
            contributors_count=None,
            api_url=api_url,
            details="GitHub /contributors API returned invalid JSON.",
        )

    if not isinstance(payload, list):
        return GitHubStatsResult(
            owner=owner,
            repo=repo,
            status="error",
            claude_present=None,
            contributors_count=None,
            api_url=api_url,
            details="Unexpected GitHub /contributors API response format.",
        )

    has_claude = any(
        isinstance(entry, dict) and str(entry.get("login", "")).strip().lower() == "claude"
        for entry in payload
    )
    if has_claude:
        return GitHubStatsResult(
            owner=owner,
            repo=repo,
            status="claude_present",
            claude_present=True,
            contributors_count=len(payload),
            api_url=api_url,
            details=(
                f"GitHub /contributors API still lists 'claude' "
                f"among {len(payload)} contributor(s)."
            ),
        )
    return GitHubStatsResult(
        owner=owner,
        repo=repo,
        status="clean",
        claude_present=False,
        contributors_count=len(payload),
        api_url=api_url,
        details=(
            f"GitHub /contributors API does not list 'claude' among {len(payload)} contributor(s)."
        ),
    )
