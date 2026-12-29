"""Tests for ``byeclaude prevent`` configuration management."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from byeclaude.exceptions import ByeClaudeError
from byeclaude.prevent import get_prevent_status, set_prevent


def test_prevent_creates_settings_and_preserves_existing_keys(tmp_path: Path) -> None:
    settings = tmp_path / ".claude" / "settings.json"
    initial = get_prevent_status(settings)
    assert not initial.exists
    assert not initial.is_disabled

    updated = set_prevent(enabled=True, settings_path=settings)
    assert updated.is_disabled
    assert json.loads(settings.read_text(encoding="utf-8")) == {"includeCoAuthoredBy": False}

    # Preserves unrelated keys when re-applied.
    settings.write_text(json.dumps({"theme": "dark", "permissions": {}}), encoding="utf-8")
    updated2 = set_prevent(enabled=True, settings_path=settings)
    assert updated2.is_disabled
    data = json.loads(settings.read_text(encoding="utf-8"))
    assert data["theme"] == "dark"
    assert data["includeCoAuthoredBy"] is False

    # Undo removes only includeCoAuthoredBy.
    reverted = set_prevent(enabled=False, settings_path=settings)
    assert not reverted.is_disabled
    data_after = json.loads(settings.read_text(encoding="utf-8"))
    assert "includeCoAuthoredBy" not in data_after
    assert data_after["theme"] == "dark"


def test_prevent_refuses_corrupt_json(tmp_path: Path) -> None:
    settings = tmp_path / "settings.json"
    settings.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(ByeClaudeError, match="Could not read"):
        set_prevent(enabled=True, settings_path=settings)
