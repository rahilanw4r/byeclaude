"""Command-line entry point for Unclaude."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from unclaude import __version__

app = typer.Typer(
    name="unclaude",
    help="Audit Claude co-author attribution in Git repositories.",
    no_args_is_help=True,
    add_completion=True,
)
console = Console()

# Match structured co-author trailers only; ordinary message prose is not attribution.
_CLAUDE_TRAILER = re.compile(
    r"(?im)^Co-authored-by:\\s*Claude(?:\\s+[^<]*)?\\s*<[^>\\r\\n]*@anthropic\\.com>\\s*$"
)


def _run_git(args: list[str], cwd: Path) -> str:
    """Run Git without a shell and return stdout, raising a useful error on failure."""
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=cwd,
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except FileNotFoundError as exc:
        raise typer.BadParameter("Git was not found. Install Git and ensure it is on PATH.") from exc
    except subprocess.CalledProcessError as exc:
        detail = exc.stderr.strip() or exc.stdout.strip() or "unknown Git error"
        raise typer.BadParameter(f"Git command failed: {detail}") from exc
    return result.stdout.strip()


def _resolve_repo(value: str) -> Path:
    """Resolve a local path or the current directory; remote repository support comes later."""
    candidate = Path(value).expanduser().resolve()
    if not candidate.exists() or not candidate.is_dir():
        raise typer.BadParameter(
            "This early CLI accepts a local repository path. OWNER/REPO support is planned."
        )
    _run_git(["rev-parse", "--show-toplevel"], candidate)
    return Path(_run_git(["rev-parse", "--show-toplevel"], candidate))


def _scan(repo: Path) -> list[tuple[str, str]]:
    """Scan reachable commit messages for the targeted Claude co-author trailer."""
    raw = _run_git(
        ["log", "--all", "--format=%H%x1f%B%x1e"],
        repo,
    )
    matches: list[tuple[str, str]] = []
    for record in raw.split("\x1e"):
        if not record.strip():
            continue
        sha, separator, message = record.partition("\x1f")
        if separator and _CLAUDE_TRAILER.search(message):
            subject = message.strip().splitlines()[0] if message.strip() else "(empty message)"
            matches.append((sha.strip(), subject))
    return matches


@app.command()
def audit(
    repository: Annotated[str, typer.Argument(help="Path to a local Git repository.")] = ".",
) -> None:
    """Audit reachable local history without modifying anything."""
    repo = _resolve_repo(repository)
    matches = _scan(repo)
    if not matches:
        console.print("[green]No matching Claude co-author trailers found in reachable local history.[/green]")
        console.print("This does not prove that GitHub's cached Contributors graph has updated.")
        raise typer.Exit(0)

    table = Table(title=f"Claude attribution matches — {repo}")
    table.add_column("Commit", style="cyan", no_wrap=True)
    table.add_column("Subject")
    for sha, subject in matches:
        table.add_row(sha[:12], subject)
    console.print(table)
    console.print(f"Found {len(matches)} matching commit(s). No files or refs were changed.")
    console.print("[yellow]History rewriting is not implemented in this development release.[/yellow]")


@app.command()
def version() -> None:
    """Print the installed Unclaude version."""
    console.print(f"Unclaude {__version__}")


@app.callback()
def main(
    ctx: typer.Context,
    show_version: Annotated[
        bool | None,
        typer.Option("--version", help="Show the installed version and exit.", is_eager=True),
    ] = None,
) -> None:
    """Unclaude command-line interface."""
    if show_version:
        version()
        raise typer.Exit()


if __name__ == "__main__":
    app()
