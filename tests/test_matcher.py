"""Tests for structured Claude co-author trailer matching and stripping."""

from __future__ import annotations

from byeclaude.matcher import (
    find_claude_trailers,
    has_claude_trailer,
    strip_claude_trailers,
    strip_claude_trailers_bytes,
)


def test_matches_standard_claude_trailer() -> None:
    msg = "Fix parser\n\nCo-authored-by: Claude <noreply@anthropic.com>\n"
    matches = find_claude_trailers(msg)
    assert len(matches) == 1
    assert matches[0].display_name == "Claude"
    assert matches[0].email == "noreply@anthropic.com"


def test_matches_claude_code_and_model_suffix() -> None:
    for name in ("Claude Code", "Claude Opus 4", "Claude Sonnet 3.7"):
        msg = f"Add feature\n\nCo-authored-by: {name} <noreply@anthropic.com>\n"
        assert has_claude_trailer(msg), f"Expected match for {name!r}"


def test_case_and_whitespace_variations() -> None:
    msg = "Refactor\n\nco-authored-by:   claude   code   <noreply@ANTHROPIC.COM>  \n"
    assert has_claude_trailer(msg)


def test_rejects_plain_prose_mentions() -> None:
    assert not has_claude_trailer("Document how Claude Code was used in this project.")
    assert not has_claude_trailer(
        "Fix bug\n\nWe discussed Co-authored-by: Claude <noreply@anthropic.com> in docs.\n"
    )


def test_rejects_trailer_like_line_inside_body_paragraph() -> None:
    msg = (
        "Add docs\n\n"
        "Example trailer:\n"
        "Co-authored-by: Claude <noreply@anthropic.com>\n\n"
        "This paragraph follows the example, so the line above is body prose.\n"
    )
    assert not has_claude_trailer(msg)


def test_rejects_unrelated_coauthors_and_domains() -> None:
    cases = [
        "Co-authored-by: Alice Example <alice@example.com>",
        "Co-authored-by: Claude <claude@not-anthropic.com>",
        "Co-authored-by: Claude <claude@evil.anthropic.com>",
        "Co-authored-by: Claude <claude@anthropic.com.evil.com>",
        "Co-authored-by: ClaudeBot <noreply@anthropic.com>",
        "Co-authored-by: Not Claude <noreply@anthropic.com>",
        "Signed-off-by: Claude <noreply@anthropic.com>",
    ]
    for msg in cases:
        assert not has_claude_trailer(msg), f"Should not match: {msg!r}"


def test_rejects_malformed_and_empty_messages() -> None:
    assert not has_claude_trailer("")
    assert not has_claude_trailer("\n\n")
    assert not has_claude_trailer("Co-authored-by: Claude noreply@anthropic.com")
    assert not has_claude_trailer("Co-authored-by: Claude <>")


def test_strip_preserves_unrelated_trailers() -> None:
    msg = (
        "Implement feature\n\n"
        "Detailed explanation mentioning Claude Code stays intact.\n\n"
        "Co-authored-by: Alice Example <alice@example.com>\n"
        "Co-authored-by: Claude <noreply@anthropic.com>\n"
        "Signed-off-by: Bob Example <bob@example.com>\n"
    )
    new_msg, removed = strip_claude_trailers(msg)
    assert len(removed) == 1
    assert "Alice Example" in new_msg
    assert "Signed-off-by: Bob Example" in new_msg
    assert "mentioning Claude Code stays intact" in new_msg
    assert "noreply@anthropic.com" not in new_msg


def test_strip_multiple_matching_trailers_and_cleans_orphaned_blank_line() -> None:
    msg = (
        "Fix bug\n\n"
        "Co-authored-by: Claude <noreply@anthropic.com>\n"
        "Co-authored-by: Claude Code <noreply@anthropic.com>\n"
    )
    new_msg, removed = strip_claude_trailers(msg)
    assert len(removed) == 2
    assert new_msg == "Fix bug\n"


def test_strip_bytes_preserves_non_utf8_content() -> None:
    raw = b"Caf\xe9 fix\n\nCo-authored-by: Claude <noreply@anthropic.com>\n"
    new_raw, removed = strip_claude_trailers_bytes(raw)
    assert len(removed) == 1
    assert new_raw == b"Caf\xe9 fix\n"


def test_strip_no_match_returns_identical_message() -> None:
    msg = "Normal commit\n\nCo-authored-by: Alice <alice@example.com>\n"
    new_msg, removed = strip_claude_trailers(msg)
    assert removed == []
    assert new_msg == msg
