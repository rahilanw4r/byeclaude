"""Rich terminal presentation helpers for ByeClaude."""

from __future__ import annotations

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


def print_audit_report(console: Console, report: AuditReport) -> None:
    """Display a concise, readable summary of a read-only audit."""
    status = report.repository
    console.print(f"[bold]Repository:[/bold] {status.root}")
    branch_label = status.current_branch or ("detached HEAD" if status.is_detached else "empty")
    console.print(
        f"[bold]Branch:[/bold] {branch_label}  |  "
        f"[bold]Local branches:[/bold] {len(status.branches)}  |  "
        f"[bold]Tags:[/bold] {len(status.tags)}  |  "
        f"[bold]Commits scanned:[/bold] {report.total_commits_scanned}"
    )

    if status.is_dirty:
        console.print(
            "[yellow]Warning:[/yellow] Working tree has uncommitted changes "
            f"({len(status.dirty_files)} entry/entries). Rewriting is blocked until clean."
        )
    if status.is_shallow:
        console.print(
            "[yellow]Warning:[/yellow] Repository is a shallow clone with incomplete history."
        )

    if report.author_matches:
        console.print(
            f"[yellow]Warning:[/yellow] {len(report.author_matches)} commit(s) list Claude as "
            "the primary author (not just a co-author trailer). ByeClaude does not rewrite "
            "primary commit authorship; use a mailmap rewrite if needed."
        )

    if not report.matches:
        console.print(
            "[green]No matching Claude co-author trailers found in reachable local history.[/green]"
        )
        console.print("This does not prove that GitHub's cached Contributors graph has updated.")
        return

    table = Table(title=f"Claude attribution matches — {status.root}")
    table.add_column("Commit", style="cyan", no_wrap=True)
    table.add_column("Subject")
    table.add_column("Matched Trailer(s)", style="yellow")
    for match in report.matches:
        trailers = "\n".join(t.raw_line for t in match.trailers)
        table.add_row(match.short_sha, match.subject, trailers)
    console.print(table)
    console.print(
        f"Found {len(report.matches)} matching commit(s) out of "
        f"{report.total_commits_scanned} scanned. No files or refs were changed."
    )


def print_rewrite_plan(console: Console, plan: RewritePlan) -> None:
    """Display a dry-run preview of a planned history rewrite."""
    status = plan.repository
    console.print(f"[bold]Repository:[/bold] {status.root}")
    console.print(f"[bold]Selected refs:[/bold] {', '.join(plan.refs) or '(none)'}")
    console.print(f"[bold]Commits scanned:[/bold] {plan.total_commits_scanned}")
    console.print(f"[bold]Matching commits:[/bold] {len(plan.matches)}")
    console.print(f"[bold]Backup directory:[/bold] {plan.backup_dir}")
    console.print(
        "[bold]Remote publication:[/bold] "
        + (f"enabled ({plan.remote or 'origin'})" if plan.include_publish else "not included")
    )

    if plan.matches:
        table = Table(title="Planned trailer removals")
        table.add_column("Commit", style="cyan", no_wrap=True)
        table.add_column("Subject")
        table.add_column("Lines to Remove", style="red")
        for match in plan.matches:
            lines = "\n".join(t.raw_line for t in match.trailers)
            table.add_row(match.short_sha, match.subject, lines)
        console.print(table)

    console.print(
        "[dim]Unchanged:[/dim] file contents, file trees, author/committer identities, "
        "timestamps, unrelated trailers, and non-matching commit prose."
    )


def print_backup_info(console: Console, backup: BackupInfo) -> None:
    """Display backup location and recovery command."""
    console.print(f"[bold green]Backup created and verified:[/bold green] {backup.bundle_path}")
    console.print(f"[dim]Metadata:[/dim] {backup.metadata_path}")
    console.print(f"[dim]SHA-256:[/dim] {backup.sha256}")
    console.print(
        "[dim]Restore command:[/dim] "
        f"byeclaude restore {backup.bundle_path} {backup.repository_root}"
    )


def print_rewrite_result(console: Console, result: RewriteResult) -> None:
    """Display the outcome of a completed local rewrite."""
    print_backup_info(console, result.backup)
    if result.rewritten_commit_count == 0:
        console.print("[green]No commits needed rewriting.[/green]")
        return

    console.print(
        f"[bold green]Rewrote {result.rewritten_commit_count} commit(s)[/bold green] "
        f"({result.directly_modified_count} directly modified, "
        f"{result.rewritten_commit_count - result.directly_modified_count} descendant(s) updated)."
    )
    if result.ref_updates:
        table = Table(title="Updated local refs")
        table.add_column("Ref", style="cyan")
        table.add_column("Old SHA")
        table.add_column("New SHA", style="green")
        for update in result.ref_updates:
            table.add_row(update.ref, update.old_sha[:12], update.new_sha[:12])
        console.print(table)

    if result.remaining_matches:
        console.print(
            f"[yellow]Warning:[/yellow] {len(result.remaining_matches)} matching commit(s) "
            "still remain in the selected refs."
        )
    else:
        console.print(
            "[green]Local verification passed:[/green] no matching Claude co-author "
            "trailers remain in the selected refs."
        )


def print_publish_plan(console: Console, plan: PublishPlan) -> None:
    """Display remote publication plan before pushing."""
    console.print(f"[bold]Remote:[/bold] {plan.remote} ({plan.remote_url})")
    table = Table(title="Refs to publish (with --force-with-lease)")
    table.add_column("Ref", style="cyan")
    table.add_column("Local SHA")
    table.add_column("Remote SHA")
    table.add_column("Status")
    for comp in plan.comparisons:
        remote_label = comp.remote_sha[:12] if comp.remote_sha else "(new ref)"
        if comp.has_remote_changed:
            state = "[red]remote moved concurrently[/red]"
        elif comp.remote_sha == comp.local_sha:
            state = "[green]up to date[/green]"
        else:
            state = "[yellow]will update[/yellow]"
        table.add_row(comp.ref, comp.local_sha[:12], remote_label, state)
    console.print(table)
    for warning in plan.warnings:
        console.print(f"[yellow]Warning:[/yellow] {warning}")


def print_publish_result(console: Console, result: PublishResult) -> None:
    """Display outcome of remote publication."""
    if not result.pushed_refs:
        console.print("[green]No remote refs needed updating.[/green]")
    else:
        console.print(
            f"[bold green]Published {len(result.pushed_refs)} ref(s) to "
            f"{result.remote}:[/bold green] {', '.join(result.pushed_refs)}"
        )
    for warning in result.warnings:
        console.print(f"[yellow]Warning:[/yellow] {warning}")


def print_local_verification(console: Console, result: LocalVerificationResult) -> None:
    """Display local verification status."""
    if result.is_clean:
        console.print(
            f"[bold green]Local history clean:[/bold green] scanned "
            f"{result.total_commits_scanned} commit(s) across {', '.join(result.refs_scanned)} "
            "and found no matching Claude co-author trailers."
        )
    else:
        console.print(
            f"[bold yellow]Matches found:[/bold yellow] {len(result.remaining_matches)} of "
            f"{result.total_commits_scanned} commit(s) still contain targeted Claude trailers."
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
        console.print(f"[bold green]{label_prefix} ({label}):[/bold green] {result.details}")
    elif result.status == "claude_present":
        console.print(f"[bold yellow]{label_prefix} ({label}):[/bold yellow] {result.details}")
    elif result.status == "computing":
        console.print(f"[bold cyan]{label_prefix} ({label}):[/bold cyan] {result.details}")
    else:
        console.print(f"[bold red]{label_prefix} ({label}):[/bold red] {result.details}")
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
    """Display a clear, unmistakable success summary at the end of cleanup."""
    lines = [
        f"[bold green]Repository cleaned:[/bold green] {target_name}",
        f"[green]•[/green] Commits rewritten: [bold]{rewritten_count}[/bold]",
    ]
    if pushed_count > 0:
        lines.append(
            f"[green]•[/green] Refs pushed to GitHub: [bold]{pushed_count}[/bold] "
            "(with --force-with-lease)"
        )
    if refreshed:
        lines.append(
            "[green]•[/green] GitHub Contributors cache: [bold]flushed[/bold] "
            "(recheck your repo page with Ctrl+Shift+R or Incognito)"
        )
    if backup_path:
        lines.append(f"[green]•[/green] Backup saved: [dim]{backup_path}[/dim]")
    lines.append("")
    lines.append("[dim]Tip: run `byeclaude prevent` once to stop future Claude trailers.[/dim]")
    console.print(
        Panel(
            "\n".join(lines),
            title="[bold green]All done![/bold green]",
            border_style="green",
            expand=False,
        )
    )
