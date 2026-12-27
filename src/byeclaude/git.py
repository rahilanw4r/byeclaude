"""Safe Git subprocess wrapper without shell interpolation."""

from __future__ import annotations

import re
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

from byeclaude.exceptions import GitError, GitNotFoundError

# Matches URL userinfo credentials such as https://user:token@github.com/...
_CREDENTIAL_URL_RE = re.compile(r"(https?://)([^/@\s]+@)", re.IGNORECASE)


def redact_secrets(text: str) -> str:
    """Redact embedded URL credentials from text before displaying or logging."""
    return _CREDENTIAL_URL_RE.sub(r"\1***@", text)


def run_git_bytes(
    args: Sequence[str],
    cwd: Path,
    *,
    check: bool = True,
    env: Mapping[str, str] | None = None,
    input_bytes: bytes | None = None,
) -> subprocess.CompletedProcess[bytes]:
    """Run Git with an argument list (never ``shell=True``) and return raw bytes."""
    cmd = ["git", *args]
    try:
        result = subprocess.run(
            cmd,
            cwd=cwd,
            input=input_bytes,
            capture_output=True,
            check=False,
            env=dict(env) if env is not None else None,
        )
    except FileNotFoundError as exc:
        raise GitNotFoundError("Git was not found. Install Git and ensure it is on PATH.") from exc

    if check and result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace").strip()
        stdout = result.stdout.decode("utf-8", errors="replace").strip()
        detail = redact_secrets(stderr or stdout or "unknown Git error")
        raise GitError(f"Git command failed: {detail}", returncode=result.returncode)
    return result


def run_git(
    args: Sequence[str],
    cwd: Path,
    *,
    check: bool = True,
    env: Mapping[str, str] | None = None,
    input_text: str | None = None,
    strip: bool = True,
) -> str:
    """Run Git without a shell and return UTF-8 decoded stdout."""
    input_bytes = input_text.encode("utf-8") if input_text is not None else None
    result = run_git_bytes(args, cwd, check=check, env=env, input_bytes=input_bytes)
    output = result.stdout.decode("utf-8", errors="replace")
    return output.strip() if strip else output


def get_git_version(cwd: Path) -> str:
    """Return the installed Git version string."""
    return run_git(["--version"], cwd)
