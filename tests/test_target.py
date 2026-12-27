"""Tests for local path and GitHub ``OWNER/REPO`` target resolution."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from unittest.mock import patch

import pytest

from byeclaude.exceptions import RepositoryError
from byeclaude.target import is_placeholder_target, open_target, parse_owner_repo


def test_parse_owner_repo_valid_shorthand() -> None:
    assert parse_owner_repo("rahilanw4r/byeclaude") == ("rahilanw4r", "byeclaude")
    assert parse_owner_repo("org-name/my_repo.py") == ("org-name", "my_repo.py")
    assert parse_owner_repo("owner/repo.git") == ("owner", "repo")
    assert parse_owner_repo("https://github.com/rahilanw4r/byeclaude") == (
        "rahilanw4r",
        "byeclaude",
    )
    assert parse_owner_repo("https://github.com/rahilanw4r/byeclaude.git") == (
        "rahilanw4r",
        "byeclaude",
    )
    assert parse_owner_repo("git@github.com:rahilanw4r/byeclaude.git") == (
        "rahilanw4r",
        "byeclaude",
    )


def test_is_placeholder_target() -> None:
    assert is_placeholder_target("owner/repo")
    assert is_placeholder_target("username/repo-name")
    assert is_placeholder_target("https://github.com/owner/repo")
    assert not is_placeholder_target("rahilanw4r/byeclaude")
    assert not is_placeholder_target(".")


def test_parse_owner_repo_rejects_paths_and_invalid_inputs() -> None:
    for value in (
        ".",
        "./owner/repo",
        "/tmp/owner/repo",
        "~/owner/repo",
        "owner\\repo",
        "owner/..",
        "owner/.",
        "https://gitlab.com/owner/repo",
        "owner/repo;rm -rf /",
        "just-a-name",
    ):
        assert parse_owner_repo(value) is None, f"Should not parse as OWNER/REPO: {value!r}"


def test_open_target_local_path_is_not_temporary(
    make_repo: Callable[[str], Path], commit_file: Callable[..., str]
) -> None:
    repo = make_repo("local-target")
    commit_file(repo, "a.txt", "1\n", "Init")
    with open_target(str(repo)) as target:
        assert target.root == repo.resolve()
        assert not target.is_temporary
        assert target.github_slug is None
    assert repo.exists()


def test_open_target_owner_repo_clones_and_cleans_up(
    make_repo: Callable[[str], Path], commit_file: Callable[..., str]
) -> None:
    source = make_repo("fake-remote")
    commit_file(source, "a.txt", "1\n", "Init")

    captured_root: Path | None = None

    def _fake_clone(owner: str, repo: str, destination: Path) -> Path:
        assert (owner, repo) == ("example", "demo")
        destination.mkdir(parents=True, exist_ok=True)
        return source.resolve()

    with (
        patch("byeclaude.target._clone_github_repo", side_effect=_fake_clone),
        open_target("example/demo") as target,
    ):
        captured_root = target.root
        assert target.is_temporary
        assert target.github_slug == ("example", "demo")
        assert target.display_name == "example/demo"

    assert captured_root == source.resolve()


def test_open_target_invalid_local_path_raises(tmp_path: Path) -> None:
    with pytest.raises(RepositoryError), open_target(str(tmp_path / "missing")):
        pass
