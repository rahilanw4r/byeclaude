"""Clean, modern Rich terminal presentation helpers for ByeClaude."""

from __future__ import annotations

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from byeclaude.models import (
    AuditReport,
    BackupInfo,
    GitHubStatsResult,
    LocalVerificationResult,
    PublishPlan,
    PublishResult,
    RewritePlan,
    RewriteResult,
)


def _short(text: str, limit: int = 56) -> str:
    """Truncate long single-line text neatly with an ellipsis."""
    cleaned = " ".join(text.split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: limit - 1] + "…"


def _meta_grid(rows: list[tuple[str, str]]) -> Table:
    """Render a compact, aligned key-value metadata block."""
    grid = Table.grid(padding=(0, 2))
    grid.add_column(style="dim", no_wrap=True)
    grid.add_column()
    for label, value in rows:
        grid.add_row(label, value)
    return grid


def _styled_table(title: str | None = None) -> Table:
    """Create a clean, rounded table with restrained styling."""
    return Table(
        title=f"[bold]{title}[/bold]" if title else None,
        title_justify="left",
        box=box.ROUNDED,
        border_style="dim",
        header_style="bold cyan",
        padding=(0, 1),
        show_edge=True,
    )


def print_audit_report(console: Console, report: AuditReport) -> None:
    """Display a clean, scannable summary of a read-only audit."""
    status = report.repository
    branch_label = status.current_branch or ("detached HEAD" if status.is_detached else "empty")

    console.print()
    console.print(
        _meta_grid(
            [
                ("Repository", f"[bold]{status.root}[/bold]"),
                (
                    "Scope",
                    f"branch [cyan]{branch_label}[/cyan] · "
                    f"{len(status.branches)} branch(es) · "
                    f"{len(status.tags)} tag(s) · "
                    f"{report.total_commits_scanned} commit(s) scanned",
                ),
            ]
        )
    )

    if status.is_dirty:
        console.print(
            f"[yellow]⚠ Working tree dirty[/yellow] ({len(status.dirty_files)} file(s)). "
            "Commit or stash before rewriting."
        )
    if status.is_shallow:
        console.print(
            "[yellow]⚠ Shallow clone[/yellow] — run `git fetch --unshallow` before rewriting."
        )
    if report.author_matches:
        console.print(
            f"[yellow]⚠ Primary author[/yellow] — {len(report.author_matches)} commit(s) list "
            "Claude as the primary author (use `--rewrite-author` to replace)."
        )

    console.print()
    if not report.matches:
        console.print(
            Panel(
                "[bold green]✓ No matching Claude co-author trailers found in reachable "
                "local history.[/bold green]\n"
                "[dim]Note: this does not guarantee GitHub's cached Contributors sidebar "
                "has updated yet.[/dim]",
                border_style="green",
                box=box.ROUNDED,
                expand=False,
            )
        )
        return

    table = _styled_table(f"Matches ({len(report.matches)})")
    table.add_column("Commit", style="cyan", no_wrap=True)
    table.add_column("Subject")
    table.add_column("Trailer(s)", style="yellow")
    for match in report.matches:
        trailers = "\n".join(t.raw_line for t in match.trailers)
        table.add_row(match.short_sha, _short(match.subject), trailers)
    console.print(table)
    console.print(
        f"[dim]Found {len(report.matches)} matching commit(s) out of "
        f"{report.total_commits_scanned} scanned. No files or refs were changed.[/dim]"
    )
    console.print()


def print_rewrite_plan(console: Console, plan: RewritePlan) -> None:
    """Display a clean dry-run preview of a planned history rewrite."""
    status = plan.repository
    refs_label = ", ".join(plan.refs) if plan.refs else "(none)"
    if len(plan.refs) > 4:
        refs_label = f"{', '.join(plan.refs[:3])} (+{len(plan.refs) - 3} more)"

    console.print()
    console.print(
        _meta_grid(
            [
                ("Repository", f"[bold]{status.root}[/bold]"),
                ("Refs", refs_label),
                (
                    "Commits",
                    f"{len(plan.matches)} matching / {plan.total_commits_scanned} scanned",
                ),
                ("Backup dir", f"[dim]{plan.backup_dir}[/dim]"),
                (
                    "Publish",
                    f"[cyan]yes[/cyan] ({plan.remote or 'origin'})"
                    if plan.include_publish
                    else "[dim]no (local only)[/dim]",
                ),
            ]
        )
    )

    if plan.matches:
        console.print()
        table = _styled_table("Planned trailer removals")
        table.add_column("Commit", style="cyan", no_wrap=True)
        table.add_column("Subject")
        table.add_column("Removing", style="red")
        for match in plan.matches:
            lines = "\n".join(t.raw_line for t in match.trailers)
            table.add_row(match.short_sha, _short(match.subject), lines)
        console.print(table)

    console.print(
        "[dim]Preserved: files, trees, authors, timestamps, unrelated trailers, "
        "and commit prose.[/dim]"
    )
    console.print()


def print_backup_info(console: Console, backup: BackupInfo) -> None:
    """Display backup location and recovery command in a neat card."""
    console.print(
        Panel(
            _meta_grid(
                [
                    ("Bundle", str(backup.bundle_path)),
                    ("SHA-256", f"[dim]{backup.sha256[:24]}…[/dim]"),
                    ("Restore", f"byeclaude restore {backup.bundle_path} {backup.repository_root}"),
                ]
            ),
            title="[bold green]✓ Backup created and verified[/bold green]",
            title_align="left",
            border_style="green",
            box=box.ROUNDED,
            expand=False,
        )
    )


def print_rewrite_result(console: Console, result: RewriteResult) -> None:
    """Display the outcome of a completed local rewrite."""
    console.print()
    print_backup_info(console, result.backup)
    if result.rewritten_commit_count == 0:
        console.print("[green]✓ No commits needed rewriting.[/green]")
        return

    descendants = result.rewritten_commit_count - result.directly_modified_count
    console.print(
        f"\n[bold green]✓ Rewrote {result.rewritten_commit_count} commit(s)[/bold green] "
        f"[dim]({result.directly_modified_count} modified, {descendants} descendant(s))[/dim]"
    )
    if result.ref_updates:
        console.print()
        table = _styled_table(f"Updated refs ({len(result.ref_updates)})")
        table.add_column("Ref", style="cyan")
        table.add_column("From", style="dim", no_wrap=True)
        table.add_column("", style="dim", no_wrap=True)
        table.add_column("To", style="green", no_wrap=True)
        for update in result.ref_updates:
            table.add_row(update.ref, update.old_sha[:12], "→", update.new_sha[:12])
        console.print(table)

    if result.remaining_matches:
        console.print(
            f"[yellow]⚠ {len(result.remaining_matches)} matching commit(s) still remain.[/yellow]"
        )
    else:
        console.print(
            "[green]✓ Local verification passed[/green] — no matching Claude trailers remain."
        )
    console.print()


def print_publish_plan(console: Console, plan: PublishPlan) -> None:
    """Display remote publication plan before pushing."""
    console.print(f"\n[bold]Remote[/bold]  {plan.remote}  [dim]({plan.remote_url})[/dim]")
    table = _styled_table("Refs to publish (--force-with-lease)")
    table.add_column("Ref", style="cyan")
    table.add_column("Local", no_wrap=True)
    table.add_column("Remote", style="dim", no_wrap=True)
    table.add_column("Status")
    for comp in plan.comparisons:
        remote_label = comp.remote_sha[:12] if comp.remote_sha else "(new)"
        if comp.has_remote_changed:
            state = "[red]moved concurrently[/red]"
        elif comp.remote_sha == comp.local_sha:
            state = "[green]up to date[/green]"
        else:
            state = "[yellow]will update[/yellow]"
        table.add_row(comp.ref, comp.local_sha[:12], remote_label, state)
    console.print(table)
    for warning in plan.warnings:
        console.print(f"[yellow]⚠ {warning}[/yellow]")


def print_publish_result(console: Console, result: PublishResult) -> None:
    """Display outcome of remote publication."""
    if not result.pushed_refs:
        console.print("[green]✓ Remote is already up to date.[/green]")
    else:
        console.print(
            f"[bold green]✓ Published {len(result.pushed_refs)} ref(s)[/bold green] "
            f"to [cyan]{result.remote}[/cyan]"
        )
    for warning in result.warnings:
        console.print(f"[yellow]⚠ {warning}[/yellow]")


def print_local_verification(console: Console, result: LocalVerificationResult) -> None:
    """Display local verification status."""
    if result.is_clean:
        console.print(
            f"[bold green]✓ Local history clean[/bold green] "
            f"[dim]({result.total_commits_scanned} commit(s) scanned across "
            f"{', '.join(result.refs_scanned)})[/dim]"
        )
    else:
        console.print(
            f"[bold yellow]⚠ Matches found:[/bold yellow] {len(result.remaining_matches)} of "
            f"{result.total_commits_scanned} commit(s) still contain Claude trailers."
        )


def print_github_verification(
    console: Console,
    result: GitHubStatsResult,
    *,
    label_prefix: str = "GitHub /stats/contributors",
    show_cache_warning: bool = True,
) -> None:
    """Display honest GitHub contributor API result."""
    label = f"{result.owner}/{result.repo}"
    if result.status == "clean":
        console.print(
            f"[bold green]✓ {label_prefix}[/bold green] [dim]({label})[/dim]  {result.details}"
        )
    elif result.status == "claude_present":
        console.print(
            f"[bold yellow]⚠ {label_prefix}[/bold yellow] [dim]({label})[/dim]  {result.details}"
        )
    elif result.status == "computing":
        console.print(
            f"[bold cyan]… {label_prefix}[/bold cyan] [dim]({label})[/dim]  {result.details}"
        )
    else:
        console.print(
            f"[bold red]✗ {label_prefix}[/bold red] [dim]({label})[/dim]  {result.details}"
        )
    if show_cache_warning:
        console.print(f"[dim]{result.cache_warning}[/dim]")


def print_completion_summary(
    console: Console,
    *,
    target_name: str,
    rewritten_count: int,
    pushed_count: int,
    refreshed: bool,
    backup_path: str | None = None,
) -> None:
    """Display a clear, aesthetic success panel at the end of cleanup."""
    rows = [
        ("Repository", f"[bold]{target_name}[/bold]"),
        ("Commits rewritten", f"[bold]{rewritten_count}[/bold]"),
    ]
    if pushed_count > 0:
        rows.append(("Refs pushed", f"[bold]{pushed_count}[/bold] [dim](--force-with-lease)[/dim]"))
    if refreshed:
        rows.append(
            (
                "Cache",
                "[bold green]flushed[/bold green] [dim](recheck with Ctrl+Shift+R)[/dim]",
            )
        )
    if backup_path:
        rows.append(("Backup", f"[dim]{backup_path}[/dim]"))

    grid = _meta_grid(rows)
    console.print()
    console.print(
        Panel(
            grid,
            title="[bold green]✓ All done![/bold green]",
            title_align="left",
            subtitle="[dim]Tip: run `byeclaude prevent` once to stop future trailers[/dim]",
            subtitle_align="left",
            border_style="green",
            box=box.ROUNDED,
            expand=False,
        )
    )
    console.print()
