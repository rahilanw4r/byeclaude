from unclaude import __version__
from unclaude.cli import _CLAUDE_TRAILER


def test_version_is_defined() -> None:
    assert __version__ == "0.1.0"


def test_matches_claude_coauthor_trailer() -> None:
    message = "Fix parser\\n\\nCo-authored-by: Claude <noreply@anthropic.com>"
    assert _CLAUDE_TRAILER.search(message)


def test_matches_claude_code_display_name() -> None:
    message = "Fix parser\\n\\nCo-authored-by: Claude Code <noreply@anthropic.com>"
    assert _CLAUDE_TRAILER.search(message)


def test_is_case_insensitive() -> None:
    message = "co-authored-by: claude <noreply@anthropic.com>"
    assert _CLAUDE_TRAILER.search(message)


def test_does_not_match_plain_claude_mention() -> None:
    message = "Document how Claude Code was used in this project."
    assert not _CLAUDE_TRAILER.search(message)


def test_does_not_match_unrelated_coauthor() -> None:
    message = "Co-authored-by: Alice Example <alice@example.com>"
    assert not _CLAUDE_TRAILER.search(message)


def test_does_not_match_anthropic_substring_in_unrelated_domain() -> None:
    message = "Co-authored-by: Claude <claude@not-anthropic.com>"
    assert not _CLAUDE_TRAILER.search(message)
