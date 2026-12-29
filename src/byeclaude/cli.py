"""Command-line entry point for ByeClaude."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

from byeclaude import __version__
from byeclaude.audit import audit_repository
from byeclaude.exceptions import ByeClaudeError
from byeclaude.github import (
    check_github_contributors,
    check_github_contributors_list,
    parse_github_repo_from_remote,
)
from byeclaude.matcher import _CLAUDE_TRAILER as _CLAUDE_TRAILER  # noqa: PLC0414
from byeclaude.output import (
    print_audit_report,
    print_completion_summary,
    print_github_verification,
    print_local_verification,
    print_publish_plan,
    print_publish_result,
    print_rewrite_plan,
    print_rewrite_result,
)
from byeclaude.prevent import get_prevent_status, set_prevent
from byeclaude.publishing import plan_publish, publish_refs
from byeclaude.recovery import restore_backup, verify_backup
from byeclaude.refresh import flush_contributors_cache
from byeclaude.repository import inspect_repository, resolve_repository, validate_for_rewrite
from byeclaude.rewrite import execute_rewrite, plan_rewrite, resolve_owner_identity
from byeclaude.target import is_placeholder_target, open_target
from byeclaude.verification import verify_local_history

app = typer.Typer(
    name="byeclaude",
    help="Audit and safely remove Claude co-author attribution from Git history.",
    no_args_is_help=True,
    add_completion=True,
)
console = Console()


def _fail(exc: Exception) -> None:
    """Print an actionable error message and exit non-zero."""
    console.print(f"[bold red]Error:[/bold red] {exc}")
    raise typer.Exit(code=1) from exc


def _resolve_target_arg(repository: str) -> str:
    """Prompt for a real repository URL/path if a placeholder like ``owner/repo`` was passed."""
    if not is_placeholder_target(repository):
        return repository
    console.print(
        f"[yellow]'{repository}' looks like an example placeholder, not a real repository.[/yellow]"
    )
    entered: str = typer.prompt("Enter your GitHub repo link, OWNER/REPO, or local path")
    return entered.strip() or repository


@app.command()
def audit(
    repository: Annotated[
        str,
        typer.Argument(help="Local repository path or GitHub OWNER/REPO shorthand."),
    ] = ".",
    ref: Annotated[
        list[str] | None,
        typer.Option("--ref", help="Limit audit to specific ref(s). Repeatable."),
    ] = None,
) -> None:
    """Audit reachable history without modifying anything."""
    try:
        resolved = _resolve_target_arg(repository)
        with open_target(resolved) as target:
            report = audit_repository(target.root, refs=ref)
    except ByeClaudeError as exc:
        _fail(exc)
        return
    print_audit_report(console, report)


@app.command()
def rewrite(
    repository: Annotated[
        str,
        typer.Argument(help="Local repository path or GitHub OWNER/REPO shorthand."),
    ] = ".",
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Preview changes without modifying the repository."),
    ] = False,
    yes: Annotated[
        bool,
        typer.Option("--yes", "-y", help="Confirm history rewriting without interactive prompt."),
    ] = False,
    ref: Annotated[
        list[str] | None,
        typer.Option("--ref", help="Limit rewrite to specific local ref(s). Repeatable."),
    ] = None,
    include_tags: Annotated[
        bool,
        typer.Option("--include-tags", help="Include local tags in the rewrite scope."),
    ] = False,
    backup_dir: Annotated[
        Path | None,
        typer.Option("--backup-dir", help="Directory where verified backups are written."),
    ] = None,
    publish_after: Annotated[
        bool,
        typer.Option(
            "--publish",
            help="Optionally publish rewritten refs with --force-with-lease after confirmation.",
        ),
    ] = False,
    remote: Annotated[
        str,
        typer.Option("--remote", help="Remote name used when --publish is enabled."),
    ] = "origin",
    refresh: Annotated[
        bool,
        typer.Option(
            "--refresh",
            help=(
                "Flush GitHub's cached Contributors sidebar after publishing "
                "(cycles default branch via temp branch)."
            ),
        ),
    ] = False,
    rewrite_author: Annotated[
        bool,
        typer.Option(
            "--rewrite-author",
            help=(
                "Also replace commits whose primary author/committer is Claude "
                "<...@anthropic.com> with your Git identity (preserves timestamps)."
            ),
        ),
    ] = False,
) -> None:
    """Remove targeted Claude co-author trailers after backup and confirmation."""
    try:
        resolved = _resolve_target_arg(repository)
        with open_target(resolved) as target:
            plan = plan_rewrite(
                target.root,
                requested_refs=ref,
                include_tags=include_tags,
                backup_dir=backup_dir,
                include_publish=publish_after,
                remote=remote if publish_after else None,
            )
            print_rewrite_plan(console, plan)

            if dry_run:
                console.print(
                    "[cyan]Dry run complete. No files, refs, or backups were modified.[/cyan]"
                )
                return

            if not plan.matches and not (rewrite_author and plan.author_matches):
                if plan.author_matches:
                    console.print(
                        f"[yellow]Found {len(plan.author_matches)} commit(s) authored directly "
                        "by Claude <...@anthropic.com>. Re-run with --rewrite-author to replace "
                        "their author/committer identity with yours.[/yellow]"
                    )
                else:
                    console.print(
                        "[green]No matching Claude co-author trailers found. "
                        "Nothing to rewrite.[/green]"
                    )
                return

            validate_for_rewrite(plan.repository)

            replacement_identity = resolve_owner_identity(target.root) if rewrite_author else None
            total_targets = len(plan.matches) + (len(plan.author_matches) if rewrite_author else 0)

            if not yes:
                confirmed = typer.confirm(
                    f"You are about to rewrite {total_targets} matching commit(s) across "
                    f"{len(plan.refs)} ref(s) in {target.display_name}. "
                    "This changes commit IDs and may affect collaborators. Continue?",
                    default=False,
                )
                if not confirmed:
                    console.print("[yellow]Cancelled. No files or refs were changed.[/yellow]")
                    raise typer.Exit(code=0)

            result = execute_rewrite(plan, replace_claude_author=replacement_identity)
            print_rewrite_result(console, result)

            if publish_after and result.rewritten_commit_count > 0:
                pub_plan = plan_publish(
                    target.root,
                    remote=remote,
                    requested_refs=list(plan.refs),
                    include_tags=include_tags,
                )
                print_publish_plan(console, pub_plan)
                if not yes:
                    push_confirmed = typer.confirm(
                        f"Push updated refs to {pub_plan.remote} ({pub_plan.remote_url}) "
                        "using --force-with-lease? Collaborators may need to rebase or re-clone.",
                        default=False,
                    )
                    if not push_confirmed:
                        console.print(
                            "[yellow]Skipped remote push. Local rewrite/backup preserved.[/yellow]"
                        )
                        return
                pub_result = publish_refs(pub_plan, target.root)
                print_publish_result(console, pub_result)
                did_refresh = False
                if refresh:
                    parsed = target.github_slug or parse_github_repo_from_remote(
                        pub_plan.remote_url
                    )
                    if parsed is not None:
                        owner, repo_name = parsed
                        ref_result = flush_contributors_cache(
                            target.root, owner, repo_name, remote=remote
                        )
                        console.print(f"[bold green]Refreshed:[/bold green] {ref_result.details}")
                        did_refresh = True
                    else:
                        console.print(
                            "[yellow]Skipping cache refresh:[/yellow] remote is not a GitHub URL."
                        )
                print_completion_summary(
                    console,
                    target_name=target.display_name,
                    rewritten_count=result.rewritten_commit_count,
                    pushed_count=len(pub_result.pushed_refs),
                    refreshed=did_refresh,
                    backup_path=str(result.backup.bundle_path),
                )
            elif target.is_temporary and not publish_after:
                console.print(
                    "[yellow]Note:[/yellow] Changes were made in a temporary clone because "
                    "--publish was not specified. Backup is preserved above. Re-run with "
                    f"`byeclaude rewrite {target.display_name} --publish` to push with "
                    "--force-with-lease."
                )
    except ByeClaudeError as exc:
        _fail(exc)
        return


@app.command()
def restore(
    bundle_path: Annotated[Path, typer.Argument(help="Path to a ByeClaude Git bundle backup.")],
    repository: Annotated[
        str, typer.Argument(help="Path to the target local Git repository.")
    ] = ".",
    yes: Annotated[
        bool,
        typer.Option("--yes", "-y", help="Confirm ref restoration without interactive prompt."),
    ] = False,
) -> None:
    """Verify a Git bundle backup and restore repository refs from it."""
    try:
        repo = resolve_repository(repository)
        verify_backup(bundle_path, repo)
    except ByeClaudeError as exc:
        _fail(exc)
        return

    console.print(f"[green]Backup verified:[/green] {bundle_path}")
    if not yes:
        confirmed = typer.confirm(
            f"Restore refs in {repo} from {bundle_path}? "
            "This resets branches/tags to backed-up SHAs.",
            default=False,
        )
        if not confirmed:
            console.print("[yellow]Cancelled. Repository was not modified.[/yellow]")
            raise typer.Exit(code=0)

    try:
        restored = restore_backup(bundle_path, repo)
    except ByeClaudeError as exc:
        _fail(exc)
        return

    console.print(
        f"[bold green]Restored {len(restored)} ref(s):[/bold green] {', '.join(restored)}"
    )


@app.command()
def publish(
    repository: Annotated[str, typer.Argument(help="Path to a local Git repository.")] = ".",
    remote: Annotated[
        str,
        typer.Option("--remote", help="Remote name to push rewritten refs to."),
    ] = "origin",
    ref: Annotated[
        list[str] | None,
        typer.Option("--ref", help="Limit publication to specific local ref(s). Repeatable."),
    ] = None,
    include_tags: Annotated[
        bool,
        typer.Option("--include-tags", help="Include local tags in publication scope."),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option("--dry-run", help="Inspect remote state without pushing."),
    ] = False,
    yes: Annotated[
        bool,
        typer.Option("--yes", "-y", help="Confirm lease-protected force push without prompt."),
    ] = False,
) -> None:
    """Publish rewritten local refs to a remote using ``--force-with-lease``."""
    try:
        plan = plan_publish(
            Path(repository),
            remote=remote,
            requested_refs=ref,
            include_tags=include_tags,
        )
    except ByeClaudeError as exc:
        _fail(exc)
        return

    print_publish_plan(console, plan)

    if dry_run:
        console.print("[cyan]Dry run complete. Nothing was pushed.[/cyan]")
        return

    if not yes:
        confirmed = typer.confirm(
            f"Push updated refs to {plan.remote} ({plan.remote_url}) using --force-with-lease? "
            "Collaborators may need to rebase or re-clone.",
            default=False,
        )
        if not confirmed:
            console.print("[yellow]Cancelled. Nothing was pushed.[/yellow]")
            raise typer.Exit(code=0)

    try:
        result = publish_refs(plan, Path(repository))
    except ByeClaudeError as exc:
        _fail(exc)
        return

    print_publish_result(console, result)


@app.command()
def verify(
    repository: Annotated[
        str,
        typer.Argument(help="Local repository path, OWNER/REPO, or GitHub HTTPS/SSH URL."),
    ] = ".",
    ref: Annotated[
        list[str] | None,
        typer.Option("--ref", help="Limit local verification to specific ref(s). Repeatable."),
    ] = None,
    github: Annotated[
        bool,
        typer.Option(
            "--github",
            help=(
                "Also query GitHub's contributor statistics API "
                "(uses GITHUB_TOKEN/GH_TOKEN env var)."
            ),
        ),
    ] = False,
    remote: Annotated[
        str,
        typer.Option("--remote", help="Remote used to infer GitHub OWNER/REPO."),
    ] = "origin",
) -> None:
    """Verify repository history and optionally check GitHub contributor statistics API."""
    try:
        resolved = _resolve_target_arg(repository)
        with open_target(resolved) as target:
            local_result = verify_local_history(target.root, refs=ref)
            print_local_verification(console, local_result)

            if github:
                if target.github_slug is not None:
                    owner, repo_name = target.github_slug
                else:
                    status = inspect_repository(target.root)
                    remote_url = status.remotes.get(remote)
                    if not remote_url:
                        console.print(
                            f"[yellow]Skipping GitHub API check:[/yellow] "
                            f"remote {remote!r} not configured."
                        )
                        return
                    parsed = parse_github_repo_from_remote(remote_url)
                    if not parsed:
                        console.print(
                            f"[yellow]Skipping GitHub API check:[/yellow] "
                            f"remote {remote!r} is not a GitHub URL."
                        )
                        return
                    owner, repo_name = parsed
                list_result = check_github_contributors_list(owner, repo_name)
                print_github_verification(
                    console,
                    list_result,
                    label_prefix="GitHub /contributors",
                    show_cache_warning=False,
                )
                gh_result = check_github_contributors(owner, repo_name)
                print_github_verification(
                    console,
                    gh_result,
                    label_prefix="GitHub /stats/contributors",
                    show_cache_warning=True,
                )
    except ByeClaudeError as exc:
        _fail(exc)
        return


@app.command()
def prevent(
    status_only: Annotated[
        bool,
        typer.Option("--status", help="Show the current Claude Code attribution setting only."),
    ] = False,
    undo: Annotated[
        bool,
        typer.Option("--undo", help="Remove the includeCoAuthoredBy override from settings.json."),
    ] = False,
    settings_path: Annotated[
        Path | None,
        typer.Option("--settings", help="Custom path to Claude Code settings.json."),
    ] = None,
) -> None:
    """Stop Claude Code from adding Co-authored-by trailers to future commits."""
    try:
        if status_only:
            current = get_prevent_status(settings_path)
            if current.is_disabled:
                console.print(
                    f"[green]Prevention is enabled:[/green] includeCoAuthoredBy is false in "
                    f"{current.settings_path}."
                )
            else:
                console.print(
                    f"[yellow]Prevention is not enabled[/yellow] in {current.settings_path}. "
                    "Run `byeclaude prevent` to disable future Claude co-author trailers."
                )
            return

        if undo:
            updated = set_prevent(enabled=False, settings_path=settings_path)
            console.print(
                f"[green]Removed includeCoAuthoredBy override[/green] from {updated.settings_path}."
            )
            return

        updated = set_prevent(enabled=True, settings_path=settings_path)
        console.print(
            f"[bold green]Done:[/bold green] set includeCoAuthoredBy: false in "
            f"{updated.settings_path}."
        )
        console.print("Future Claude Code commits will no longer add Claude co-author trailers.")
    except ByeClaudeError as exc:
        _fail(exc)
        return


@app.command()
def refresh(
    repository: Annotated[
        str,
        typer.Argument(help="Local repository path, OWNER/REPO, or GitHub HTTPS/SSH URL."),
    ] = ".",
    remote: Annotated[
        str,
        typer.Option("--remote", help="Remote name pointing to the GitHub repository."),
    ] = "origin",
    yes: Annotated[
        bool,
        typer.Option("--yes", "-y", help="Confirm default-branch toggle without prompt."),
    ] = False,
) -> None:
    """Flush GitHub's cached Contributors sidebar without leaving commits on your default branch."""
    try:
        resolved = _resolve_target_arg(repository)
        with open_target(resolved) as target:
            if target.github_slug is not None:
                owner, repo_name = target.github_slug
            else:
                status = inspect_repository(target.root)
                remote_url = status.remotes.get(remote)
                if not remote_url:
                    console.print(f"[yellow]Error:[/yellow] remote {remote!r} is not configured.")
                    raise typer.Exit(code=1)
                parsed = parse_github_repo_from_remote(remote_url)
                if not parsed:
                    console.print(f"[yellow]Error:[/yellow] remote {remote!r} is not a GitHub URL.")
                    raise typer.Exit(code=1)
                owner, repo_name = parsed

            if not yes:
                confirmed = typer.confirm(
                    f"Flush GitHub's Contributors cache for {owner}/{repo_name} by briefly "
                    "switching the default branch to a temporary branch and right back? "
                    "(No commit is added to your default branch.)",
                    default=False,
                )
                if not confirmed:
                    console.print("[yellow]Cancelled.[/yellow]")
                    raise typer.Exit(code=0)

            res = flush_contributors_cache(target.root, owner, repo_name, remote=remote)
            console.print(f"[bold green]Done:[/bold green] {res.details}")
            if res.stats_status_code == 202:
                console.print(
                    "[cyan]GitHub is now recalculating /stats/contributors (HTTP 202). "
                    "Recheck the homepage in a minute (or Incognito).[/cyan]"
                )
    except ByeClaudeError as exc:
        _fail(exc)
        return


@app.command()
def upgrade() -> None:
    """Upgrade ByeClaude using the detected installer (pipx, uv, or pip)."""
    import shutil
    import subprocess
    import sys

    executable = str(Path(sys.executable).resolve())
    if "pipx" in executable and shutil.which("pipx"):
        cmd = ["pipx", "upgrade", "byeclaude"]
    elif "uv" in executable and shutil.which("uv"):
        cmd = ["uv", "tool", "upgrade", "byeclaude"]
    else:
        cmd = [sys.executable, "-m", "pip", "install", "--upgrade", "byeclaude"]

    console.print(f"[cyan]Running:[/cyan] {' '.join(cmd)}")
    try:
        result = subprocess.run(cmd, check=False)
    except OSError as exc:
        _fail(exc)
        return
    if result.returncode != 0:
        raise typer.Exit(code=result.returncode)


@app.command()
def version() -> None:
    """Print the installed ByeClaude version."""
    console.print(f"ByeClaude {__version__}")


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    show_version: Annotated[
        bool | None,
        typer.Option("--version", help="Show the installed version and exit.", is_eager=True),
    ] = None,
) -> None:
    """ByeClaude command-line interface."""
    if show_version:
        version()
        raise typer.Exit()
    if ctx.invoked_subcommand is None:
        console.print(ctx.get_help())
        raise typer.Exit()


if __name__ == "__main__":
    app()
