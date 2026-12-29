"""Tests for local verification and GitHub contributor statistics API parsing."""

from __future__ import annotations

import io
import json
import urllib.error
from typing import Any
from unittest.mock import patch

from byeclaude.github import (
    check_github_contributors,
    check_github_contributors_list,
    parse_github_repo_from_remote,
)


class _FakeHTTPResponse:
    def __init__(self, status_code: int, body: str) -> None:
        self._status_code = status_code
        self._body = body.encode("utf-8")

    def getcode(self) -> int:
        return self._status_code

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> _FakeHTTPResponse:
        return self

    def __exit__(self, *args: Any) -> None:
        return None


def test_parse_github_repo_from_remote_variants() -> None:
    assert parse_github_repo_from_remote("https://github.com/owner/repo.git") == ("owner", "repo")
    assert parse_github_repo_from_remote("https://github.com/owner/repo") == ("owner", "repo")
    assert parse_github_repo_from_remote("git@github.com:owner/repo.git") == ("owner", "repo")
    assert parse_github_repo_from_remote("ssh://git@github.com/owner/repo.git") == ("owner", "repo")
    assert parse_github_repo_from_remote("https://gitlab.com/owner/repo.git") is None


def test_github_stats_202_reports_computing() -> None:
    with patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(202, "{}")):
        res = check_github_contributors("owner", "repo")
    assert res.status == "computing"
    assert res.claude_present is None


def test_github_stats_detects_claude_and_clean() -> None:
    with_claude = json.dumps(
        [
            {"author": {"login": "alice"}},
            {"author": {"login": "claude"}},
        ]
    )
    with patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(200, with_claude)):
        res = check_github_contributors("owner", "repo")
    assert res.status == "claude_present"
    assert res.claude_present is True
    assert res.contributors_count == 2

    without_claude = json.dumps([{"author": {"login": "alice"}}])
    with patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(200, without_claude)):
        res = check_github_contributors("owner", "repo")
    assert res.status == "clean"
    assert res.claude_present is False


def test_github_stats_handles_http_errors() -> None:
    err_403 = urllib.error.HTTPError(
        "https://api.github.com/repos/o/r/stats/contributors",
        403,
        "Forbidden",
        {},  # type: ignore[arg-type]
        io.BytesIO(b""),
    )
    with patch("urllib.request.urlopen", side_effect=err_403):
        res = check_github_contributors("o", "r")
    assert res.status == "unauthorized"

    err_404 = urllib.error.HTTPError(
        "https://api.github.com/repos/o/r/stats/contributors",
        404,
        "Not Found",
        {},  # type: ignore[arg-type]
        io.BytesIO(b""),
    )
    with patch("urllib.request.urlopen", side_effect=err_404):
        res = check_github_contributors("o", "r")
    assert res.status == "not_found"


def test_github_contributors_list_detects_claude_and_clean() -> None:
    with_claude = json.dumps([{"login": "rahilanw4r"}, {"login": "claude"}])
    with patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(200, with_claude)):
        res = check_github_contributors_list("owner", "repo")
    assert res.status == "claude_present"
    assert res.claude_present is True

    without_claude = json.dumps([{"login": "rahilanw4r"}])
    with patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(200, without_claude)):
        res = check_github_contributors_list("owner", "repo")
    assert res.status == "clean"
    assert res.claude_present is False
