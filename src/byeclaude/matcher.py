"""Precise matching and removal of structured Claude co-author trailers.

Matching policy
---------------
Only lines inside the commit message's **trailer block** (the final paragraph of
``Key: Value`` lines) are inspected. This prevents accidental matches against
ordinary prose mentions of Claude anywhere in the commit subject or body.

A line matches when all of the following hold:
1. It is a structured ``Co-authored-by:`` trailer (case-insensitive).
2. Its display name starts with ``Claude`` (case-insensitive), optionally followed
   by whitespace and additional descriptor text such as ``Code`` or a model name
   (for example ``Claude Code`` or ``Claude Opus 4``). Prefix collisions such as
   ``ClaudeBot`` or ``Claudette`` do not match.
3. Its email address belongs to the exact ``anthropic.com`` domain
   (for example ``noreply@anthropic.com``). Subdomain lookalikes or substrings
   such as ``not-anthropic.com`` or ``evil.anthropic.com`` do not match.
"""

from __future__ import annotations

import re

from byeclaude.models import TrailerMatch

# Matches a single structured trailer line (generic Git trailer syntax).
_GENERIC_TRAILER_RE = re.compile(r"^[A-Za-z][A-Za-z0-9-]*:\s*.+$")

# Matches targeted Claude co-author trailers specifically.
_CLAUDE_TRAILER_RE = re.compile(
    r"(?m)^(?i:Co-authored-by):[ \t]*"
    r"(?P<name>(?i:Claude)(?:[ \t]+[^<>\r\n]+?)?)"
    r"[ \t]*<"
    r"(?P<email>[A-Za-z0-9._%+-]+@(?i:anthropic\.com))"
    r">[ \t]*$"
)

# Public alias for backwards compatibility with earlier tests/callers.
_CLAUDE_TRAILER = _CLAUDE_TRAILER_RE


def _split_lines_keepends(text: str) -> list[str]:
    """Split text into lines preserving each line's original line ending."""
    if not text:
        return []
    return text.splitlines(keepends=True)


def _strip_eol(line: str) -> tuple[str, str]:
    """Return ``(content, eol)`` for a line with optional CRLF or LF ending."""
    if line.endswith("\r\n"):
        return line[:-2], "\r\n"
    if line.endswith("\n") or line.endswith("\r"):
        return line[:-1], line[-1]
    return line, ""


def _trailer_block_range(lines: list[str]) -> tuple[int, int] | None:
    """Return ``(start, end)`` indices (half-open) of the commit message trailer block.

    Returns ``None`` if the message has no trailer block.
    A trailer block is the last non-empty paragraph of lines where every non-empty
    line looks like a ``Key: Value`` Git trailer.
    """
    if not lines:
        return None

    end = len(lines)
    while end > 0 and _strip_eol(lines[end - 1])[0].strip() == "":
        end -= 1
    if end == 0:
        return None

    start = end
    while start > 0:
        content, _ = _strip_eol(lines[start - 1])
        if content.strip() == "":
            break
        start -= 1

    paragraph = lines[start:end]
    # Every line in the final paragraph must be a structured trailer (or a
    # continuation line starting with whitespace).
    has_trailer = False
    for line in paragraph:
        content, _ = _strip_eol(line)
        if _GENERIC_TRAILER_RE.match(content):
            has_trailer = True
        elif has_trailer and (content.startswith(" ") or content.startswith("\t")):
            continue
        else:
            return None

    return (start, end) if has_trailer else None


def find_claude_trailers(message: str) -> list[TrailerMatch]:
    """Return all targeted Claude co-author trailers found in ``message``."""
    lines = _split_lines_keepends(message)
    block = _trailer_block_range(lines)
    if block is None:
        return []

    start, end = block
    matches: list[TrailerMatch] = []
    for idx in range(start, end):
        content, _ = _strip_eol(lines[idx])
        match = _CLAUDE_TRAILER_RE.match(content)
        if match:
            matches.append(
                TrailerMatch(
                    line_index=idx,
                    raw_line=content,
                    display_name=match.group("name").strip(),
                    email=match.group("email"),
                )
            )
    return matches


def has_claude_trailer(message: str) -> bool:
    """Return True if ``message`` contains a targeted Claude co-author trailer."""
    return len(find_claude_trailers(message)) > 0


def strip_claude_trailers(message: str) -> tuple[str, list[TrailerMatch]]:
    """Remove only targeted Claude co-author trailers from ``message``.

    Returns ``(new_message, removed_matches)``. If no targeted trailers are found,
    ``message`` is returned unchanged along with an empty list.
    """
    matches = find_claude_trailers(message)
    if not matches:
        return message, []

    lines = _split_lines_keepends(message)
    remove_indices = {m.line_index for m in matches}
    block = _trailer_block_range(lines)
    assert block is not None
    start, end = block

    remaining_in_block = [lines[i] for i in range(start, end) if i not in remove_indices]
    before = lines[:start]
    after = lines[end:]

    if not remaining_in_block:
        # Remove orphaned blank lines directly preceding the emptied trailer block.
        while before and _strip_eol(before[-1])[0].strip() == "":
            before.pop()
        if before:
            # Restore a trailing newline if the original message ended with one.
            _, prev_eol = _strip_eol(before[-1])
            _, last_eol = _strip_eol(lines[end - 1])
            if last_eol and not prev_eol:
                content, _ = _strip_eol(before[-1])
                before[-1] = content + last_eol
        new_message = "".join(before + after)
    else:
        new_message = "".join(before + remaining_in_block + after)

    return new_message, matches


def strip_claude_trailers_bytes(raw_message: bytes) -> tuple[bytes, list[TrailerMatch]]:
    """Strip targeted Claude co-author trailers from a raw commit message byte string.

    Uses ``latin-1`` as a lossless 1:1 byte-to-str codec only when UTF-8 decoding fails,
    so non-UTF-8 commit messages are preserved byte-for-byte outside removed trailer lines.
    """
    try:
        decoded = raw_message.decode("utf-8")
        encoding = "utf-8"
    except UnicodeDecodeError:
        decoded = raw_message.decode("latin-1")
        encoding = "latin-1"

    new_text, removed = strip_claude_trailers(decoded)
    if not removed:
        return raw_message, []
    return new_text.encode(encoding), removed
