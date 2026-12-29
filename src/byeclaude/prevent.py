"""Configure Claude Code to stop adding Co-authored-by attribution trailers."""

from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from byeclaude.exceptions import ByeClaudeError

_SETTING_KEY = "includeCoAuthoredBy"


@dataclass(frozen=True)
class PreventStatus:
    """Current state of the ``includeCoAuthoredBy`` setting in Claude Code."""

    settings_path: Path
    exists: bool
    value: bool | None

    @property
    def is_disabled(self) -> bool:
        """Return True when Claude Code co-author attribution is explicitly disabled."""
        return self.value is False


def default_claude_settings_path() -> Path:
    """Return the default Claude Code user settings path (``~/.claude/settings.json``)."""
    return Path.home() / ".claude" / "settings.json"


def _read_settings(settings_path: Path) -> tuple[bool, dict[str, Any]]:
    """Read and validate JSON object from ``settings_path``."""
    if not settings_path.exists():
        return False, {}
    try:
        raw = settings_path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (OSError, json.JSONDecodeError) as exc:
        raise ByeClaudeError(
            f"Could not read Claude Code settings at {settings_path}: {exc}. "
            "Fix the JSON manually before retrying."
        ) from exc
    if not isinstance(data, dict):
        raise ByeClaudeError(
            f"Expected a JSON object in {settings_path}, found {type(data).__name__}."
        )
    return True, data


def _write_settings_atomic(settings_path: Path, data: dict[str, Any]) -> None:
    """Atomically write JSON settings to ``settings_path``."""
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, indent=2) + "\n"
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=settings_path.parent,
            prefix=".settings-",
            suffix=".tmp",
            delete=False,
        ) as handle:
            handle.write(payload)
            tmp_path = Path(handle.name)
        tmp_path.replace(settings_path)
    except OSError as exc:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
        raise ByeClaudeError(
            f"Could not write Claude Code settings to {settings_path}: {exc}"
        ) from exc


def get_prevent_status(settings_path: Path | None = None) -> PreventStatus:
    """Inspect ``includeCoAuthoredBy`` without modifying any file."""
    path = (settings_path or default_claude_settings_path()).expanduser()
    exists, data = _read_settings(path)
    raw_value = data.get(_SETTING_KEY)
    value = raw_value if isinstance(raw_value, bool) else None
    return PreventStatus(settings_path=path, exists=exists, value=value)


def set_prevent(enabled: bool = True, settings_path: Path | None = None) -> PreventStatus:
    """Enable or disable prevention of future Claude co-author trailers.

    When ``enabled=True``, sets ``"includeCoAuthoredBy": false`` in
    ``~/.claude/settings.json`` while preserving all other keys.
    When ``enabled=False``, removes the ``"includeCoAuthoredBy"`` override.
    """
    path = (settings_path or default_claude_settings_path()).expanduser()
    _exists, data = _read_settings(path)
    if enabled:
        data[_SETTING_KEY] = False
        new_value: bool | None = False
    else:
        data.pop(_SETTING_KEY, None)
        new_value = None
    _write_settings_atomic(path, data)
    return PreventStatus(settings_path=path, exists=True, value=new_value)
