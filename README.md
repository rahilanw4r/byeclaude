# ByeClaude

**Audit and remove Claude co-author attribution from Git history.**

ByeClaude is an independent, open-source Python command-line tool that helps repository owners audit reachable Git history for structured Claude co-author trailers, create verified backups, safely rewrite local commit history, optionally publish rewritten refs with lease protection, and check GitHub contributor statistics honestly.

> **Important:** Rewriting Git history changes commit IDs for modified commits and all of their descendants. Always review the dry-run output, keep the verified backup, and coordinate with collaborators before publishing rewritten history. Only use ByeClaude on repositories you own or administer.

## What ByeClaude does

- **Read-only audit (`byeclaude audit`)**: inspect repository state, refs, and reachable commit history for targeted Claude co-author trailers without modifying files or refs.
- **Precise trailer matching**: target only structured `Co-authored-by:` trailers in the commit message trailer block referencing `Claude` (or `Claude <descriptor>`, e.g., `Claude Code`) with an exact `@anthropic.com` email address. Ordinary prose mentions of Claude, unrelated co-authors, and unrelated domains are never matched.
- **Dry-run preview (`byeclaude rewrite --dry-run`)**: show selected refs, commits scanned, matching commits, exact trailer lines to be removed, backup directory, and what stays unchanged.
- **Mandatory verified backup**: create and verify a complete Git bundle backup (plus JSON metadata and SHA-256 checksum) outside the working tree before any history mutation.
- **Object-level history rewrite (`byeclaude rewrite`)**: rewrite only matching commits and their descendants using Git plumbing (`git rev-list`, `git cat-file`, `git hash-object`, atomic `git update-ref --stdin`) — no shell scripts and no `shell=True`. Preserves file trees, author and committer identities, timestamps, merge topology, unrelated trailers, non-UTF-8 encodings, and unaffected commit SHAs.
- **Restore from backup (`byeclaude restore`)**: verify backup integrity (SHA-256 + `git bundle verify`) and restore backed-up refs atomically, including the currently checked-out branch.
- **Optional lease-protected publish (`byeclaude publish`)**: compare local refs with live remote refs via `git ls-remote`, block concurrent remote updates, and push only selected refs using explicit `--force-with-lease=<ref>:<expected_sha>` after confirmation.
- **Honest verification (`byeclaude verify`)**: verify local history is clean and optionally query GitHub's contributor statistics API (`--github`), distinguishing HTTP 202 (`computing`) from clean results and cached website graphs.

## What ByeClaude does not do

- It is not a general-purpose AI attribution remover.
- It does not remove ordinary mentions of Claude in commit message prose.
- It does not bypass branch protection or force-overwrite concurrent remote updates.
- It does not accept GitHub tokens via CLI arguments (use `GITHUB_TOKEN` or `GH_TOKEN` environment variables).
- It does not guarantee immediate updates to GitHub's cached website Contributors graph.

## Status

**Early development (`0.1.0`) — alpha.**

Core local audit, rewrite, backup/restore, lease-protected publishing, and GitHub API verification workflows are implemented and covered by automated tests. Continue to validate carefully on a clone or with a backup before rewriting important repositories.

## Requirements

- Python 3.10 or newer
- Git installed and available on `PATH`
- Target platforms: Linux, macOS, Windows

## Installation (from source)

```bash
git clone https://github.com/rahilanw4r/byeclaude.git
cd byeclaude
python -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

## Usage

```console
# Show help and version
byeclaude --help
byeclaude --version

# Read-only audit of a local repository or GitHub OWNER/REPO
byeclaude audit
byeclaude audit /path/to/repository
byeclaude audit OWNER/REPO

# Preview changes without modifying the repository or creating a backup
byeclaude rewrite /path/to/repository --dry-run
byeclaude rewrite OWNER/REPO --dry-run

# Rewrite local history after creating a verified backup and confirming interactively
byeclaude rewrite /path/to/repository

# Rewrite and optionally publish with --force-with-lease (after separate confirmation)
byeclaude rewrite /path/to/repository --publish
byeclaude rewrite OWNER/REPO --publish

# Limit scope to specific refs or include tags
byeclaude rewrite /path/to/repository --ref main --include-tags

# Verify local history (and optionally query GitHub contributor statistics API)
byeclaude verify /path/to/repository
byeclaude verify /path/to/repository --github

# Preview and optionally publish rewritten refs with --force-with-lease
byeclaude publish /path/to/repository --dry-run
byeclaude publish /path/to/repository --remote origin

# Restore repository refs from a verified backup bundle
byeclaude restore /path/to/backup.bundle /path/to/repository
```

## Matching policy

Only lines inside a commit message's **trailer block** (the final paragraph of `Key: Value` lines) are evaluated:

| Example | Matched? |
| --- | --- |
| `Co-authored-by: Claude <noreply@anthropic.com>` | Yes |
| `Co-authored-by: Claude Code <noreply@anthropic.com>` | Yes |
| `co-authored-by: claude <noreply@anthropic.com>` | Yes |
| `Document how Claude Code was used in this project.` | No |
| `Co-authored-by: Alice Example <alice@example.com>` | No |
| `Co-authored-by: Claude <claude@not-anthropic.com>` | No |
| `Co-authored-by: Claude <claude@evil.anthropic.com>` | No |
| `Co-authored-by: ClaudeBot <noreply@anthropic.com>` | No |

## Safety and recovery model

- Refuses destructive operations on dirty working trees and shallow clones.
- Uses argument lists with `subprocess.run` — never `shell=True`.
- Redacts embedded URL credentials (`https://user:token@...`) in output and errors.
- Always creates and verifies a Git bundle backup in `~/.byeclaude/backups/<repo>/` (or `--backup-dir`) before rewriting. Backups are never deleted automatically.
- Updates refs atomically with old-SHA verification (`git update-ref --stdin`).
- Requires explicit confirmation (`default=False`) for rewriting, restoring, and publishing.
- Uses `--force-with-lease` on remote pushes and never deletes unrelated remote refs.

To recover from any rewrite, run:

```console
byeclaude restore /path/to/backup.bundle /path/to/repository
```

## Development and testing

```bash
python -m ruff format --check .
python -m ruff check .
python -m mypy src/byeclaude
python -m pytest --cov=byeclaude
python -m build
```

## License

ByeClaude is distributed under the MIT License. See [LICENSE](LICENSE).

ByeClaude is an independent implementation and is not a fork of Declaude.
