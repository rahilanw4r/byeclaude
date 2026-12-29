"""Tests for GitHub Contributors cache flush helper."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import pytest
from tests.conftest import git

from byeclaude.exceptions import GitHubError
from byeclaude.refresh import (
    _github_api_request,
    _warm_stats_endpoint,
    flush_contributors_cache,
    get_default_branch,
    resolve_github_token,
    set_default_branch,
)


def test_flush_requires_github_token(
    make_repo: Callable[[str], Path], commit_file: Callable[..., str]
) -> None:
    repo = make_repo("no-token")
    commit_file(repo, "a.txt", "1\n", "Init")
    with (
        patch("byeclaude.refresh.resolve_github_token", return_value=None),
        pytest.raises(GitHubError, match="authentication is required"),
    ):
        flush_contributors_cache(repo, "owner", "repo")


def test_flush_cycles_default_branch_and_cleans_up_temp_branch(
    make_repo: Callable[[str], Path],
    commit_file: Callable[..., str],
    tmp_path: Path,
) -> None:
    bare = tmp_path / "remote.git"
    bare.mkdir()
    git(bare, "init", "--bare", "-b", "main")

    repo = make_repo("flush")
    orig_head = commit_file(repo, "a.txt", "1\n", "Clean commit")
    git(repo, "remote", "add", "origin", str(bare))
    git(repo, "push", "-u", "origin", "main")

    branch_calls: list[str] = []

    def _fake_set_default(_owner: str, _repo: str, branch: str, _token: str) -> None:
        branch_calls.append(branch)

    with (
        patch("byeclaude.refresh.resolve_github_token", return_value="fake-token"),
        patch("byeclaude.refresh.get_default_branch", return_value="main"),
        patch("byeclaude.refresh.set_default_branch", side_effect=_fake_set_default),
        patch("byeclaude.refresh._warm_stats_endpoint", return_value=202),
    ):
        res = flush_contributors_cache(repo, "owner", "repo", remote="origin", settle_seconds=0.0)

    assert res.default_branch == "main"
    assert res.stats_status_code == 202
    assert len(branch_calls) == 2
    assert branch_calls[0].startswith("byeclaude-refresh-")
    assert branch_calls[1] == "main"
    # Original main branch is completely untouched (no junk commit).
    assert git(repo, "rev-parse", "refs/heads/main") == orig_head
    assert git(bare, "rev-parse", "refs/heads/main") == orig_head
    # Temporary branch was deleted locally and on the remote.
    assert git(bare, "branch", "--list", branch_calls[0]) == ""
    assert git(repo, "branch", "--list", branch_calls[0]) == ""


def test_resolve_github_token_sources() -> None:
    assert resolve_github_token("explicit") == "explicit"
    with patch("byeclaude.refresh.get_env_token", return_value="env-tok"):
        assert resolve_github_token() == "env-tok"

    class _FakeProc:
        returncode = 0
        stdout = "gh-tok\n"

    with (
        patch("byeclaude.refresh.get_env_token", return_value=None),
        patch("shutil.which", return_value="/usr/bin/gh"),
        patch("subprocess.run", return_value=_FakeProc()),
    ):
        assert resolve_github_token() == "gh-tok"

    with (
        patch("byeclaude.refresh.get_env_token", return_value=None),
        patch("shutil.which", return_value=None),
    ):
        assert resolve_github_token() is None


def test_github_api_helpers_and_warm_stats() -> None:
    import json
    from typing import Any

    class _Resp:
        def __init__(self, code: int, body: str) -> None:
            self._code = code
            self._body = body.encode("utf-8")

        def getcode(self) -> int:
            return self._code

        def read(self) -> bytes:
            return self._body

        def __enter__(self) -> _Resp:
            return self

        def __exit__(self, *args: Any) -> None:
            return None

    with patch(
        "urllib.request.urlopen", return_value=_Resp(200, json.dumps({"default_branch": "main"}))
    ):
        assert get_default_branch("owner", "repo", "tok") == "main"

    with patch("urllib.request.urlopen", return_value=_Resp(200, "{}")):
        set_default_branch("owner", "repo", "main", "tok")
        code, body = _github_api_request("GET", "https://api.github.com/repos/o/r", "tok")
        assert code == 200
        assert body == "{}"

    with patch("urllib.request.urlopen", return_value=_Resp(202, "")):
        assert _warm_stats_endpoint("owner", "repo", "tok") == 202

    with patch("urllib.request.urlopen", side_effect=OSError("offline")):
        assert _warm_stats_endpoint("owner", "repo", "tok") is None
