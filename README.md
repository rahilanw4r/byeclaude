# ByeClaude

[![PyPI version](https://img.shields.io/pypi/v/byeclaude.svg)](https://pypi.org/project/byeclaude/)
[![Python 3.10+](https://img.shields.io/pypi/pyversions/byeclaude.svg)](https://pypi.org/project/byeclaude/)
[![CI](https://github.com/rahilanw4r/byeclaude/actions/workflows/ci.yml/badge.svg)](https://github.com/rahilanw4r/byeclaude/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Safely audit and remove Claude co-author attribution from Git history.**

ByeClaude is an independent, open-source Python CLI that finds and removes structured `Co-authored-by: Claude` trailers from Git commit history — without touching ordinary commit prose, genuine authorship, file trees, or unrelated trailers.

> **Important:** Rewriting Git history changes commit IDs for modified commits and their descendants. Always preview with `--dry-run`, keep the verified backup, and coordinate with collaborators before publishing rewritten history. Only use ByeClaude on repositories you own or administer.

---

## Install

Recommended (isolated global CLI on Linux, macOS, and Windows):

```bash
pipx install byeclaude
```

Alternative options:

```bash
# Using uv
uv tool install byeclaude

# Inside a virtual environment
pip install byeclaude
```

**Requirements:** Python 3.10+ and Git on `PATH`.
*(Optional: GitHub CLI `gh` logged in via `gh auth login`, or `GITHUB_TOKEN` in your environment, if you want to run `byeclaude refresh` to flush GitHub's cached homepage Contributors sidebar.)*

To upgrade an existing installation:

```bash
byeclaude upgrade
# or directly: pipx upgrade byeclaude / uv tool upgrade byeclaude / pip install --upgrade byeclaude
```

On Windows, if `Scripts/` is not on your `PATH`, you can always run:

```bash
python -m byeclaude --help
```

---

## Quick start

```bash
# 1. Read-only audit (changes nothing)
#    Accepts a local path, OWNER/REPO, or a full GitHub HTTPS/SSH URL
byeclaude audit https://github.com/OWNER/REPO
byeclaude audit OWNER/REPO
byeclaude audit                  # inside a local clone

# 2. Preview exact trailer lines that would be removed
byeclaude rewrite --dry-run

# 3. Rewrite locally (creates a verified backup and asks for confirmation)
byeclaude rewrite

# 4. Verify local history (optionally check GitHub contributor stats API)
byeclaude verify
byeclaude verify --github

# 5. Publish rewritten refs safely with --force-with-lease
byeclaude publish --dry-run
byeclaude publish
```

You can also rewrite, publish, and flush GitHub's Contributors sidebar cache in one command:

```bash
byeclaude rewrite https://github.com/OWNER/REPO --include-tags --publish --refresh
```

Or flush the cache anytime on an already-cleaned repo:

```bash
byeclaude refresh https://github.com/OWNER/REPO
```

> **Tip:** If you accidentally copy-paste a placeholder like `owner/repo` or `username/repo-name`, ByeClaude detects it and prompts you for your real repository link.

---

## Commands

| Command | Description |
| --- | --- |
| `byeclaude audit [TARGET]` | Read-only scan of reachable history (local path, `OWNER/REPO`, or GitHub HTTPS/SSH URL). |
| `byeclaude rewrite [TARGET]` | Remove matching trailers after a verified backup and confirmation (local path, `OWNER/REPO`, or GitHub URL). Supports `--dry-run`, `--ref`, `--include-tags`, `--backup-dir`, `--publish`, `--refresh`, `--remote`, and `--yes`. |
| `byeclaude refresh [TARGET]` | Flush GitHub's cached homepage Contributors sidebar by briefly cycling the default branch via a disposable branch (no commit added to `main`). Uses `GITHUB_TOKEN`, `GH_TOKEN`, or `gh auth login`. |
| `byeclaude verify [TARGET]` | Verify repository history is clean (local path, `OWNER/REPO`, or GitHub HTTPS/SSH URL). Add `--github` to query GitHub's contributor statistics API using `GITHUB_TOKEN` / `GH_TOKEN`. |
| `byeclaude publish [TARGET]` | Push rewritten refs using explicit `--force-with-lease` after checking live remote state with `git ls-remote`. Supports `--dry-run`, `--ref`, `--include-tags`, `--remote`, and `--yes`. |
| `byeclaude restore BUNDLE [REPO]` | Verify a backup bundle (SHA-256 + `git bundle verify`) and restore refs atomically, including the checked-out branch. |
| `byeclaude prevent` | Set `includeCoAuthoredBy: false` in `~/.claude/settings.json` so future Claude Code commits don't add attribution trailers. Supports `--status` and `--undo`. |
| `byeclaude upgrade` | Upgrade ByeClaude using the detected installer (`pipx`, `uv`, or `pip`). |
| `byeclaude version` | Print the installed ByeClaude version. |

---

## Matching policy

ByeClaude inspects **only the trailer block** of a commit message (the final paragraph of `Key: Value` lines). Ordinary prose is never modified.

| Commit message line | Matched? |
| --- | --- |
| `Co-authored-by: Claude <noreply@anthropic.com>` | Yes |
| `Co-authored-by: Claude Code <noreply@anthropic.com>` | Yes |
| `co-authored-by: claude <noreply@anthropic.com>` | Yes |
| `Document how Claude Code was used in this project.` | No |
| `Co-authored-by: Alice Example <alice@example.com>` | No |
| `Co-authored-by: Claude <claude@not-anthropic.com>` | No |
| `Co-authored-by: Claude <claude@evil.anthropic.com>` | No |
| `Co-authored-by: ClaudeBot <noreply@anthropic.com>` | No |

---

## Safety & recovery

- **Object-level rewrite engine:** Uses Git plumbing (`git rev-list`, `git cat-file`, `git hash-object`, atomic `git update-ref --stdin`) — no shell scripts and never `shell=True`.
- **Preserves what matters:** File contents, file trees, author and committer identities, timestamps, merge topology, unrelated trailers, non-UTF-8 commit messages, and unaffected commit SHAs.
- **Safety guards:** Refuses destructive operations on dirty working trees and shallow clones. Blocks remote pushes when concurrent collaborator updates are detected.
- **Mandatory verified backup:** Every rewrite creates a full Git bundle plus SHA-256 metadata in `~/.byeclaude/backups/<repo>/` (or `--backup-dir`) before touching any ref. Backups are never deleted automatically.
- **Explicit confirmation:** Rewriting, restoring, and publishing all default to **No**.
- **No secret handling:** Uses your existing Git credentials (SSH, Credential Manager, `gh`, keychain). Optional GitHub API checks read `GITHUB_TOKEN` / `GH_TOKEN` from the environment only — never from CLI flags. Embedded URL credentials are redacted in output and errors.

To revert a rewrite at any time:

```bash
byeclaude restore /path/to/backup.bundle /path/to/repository
```

---

## GitHub Contributors graph note

Removing `Co-authored-by: Claude` from commit history and force-pushing does **not** guarantee `@claude` disappears from GitHub's website immediately. GitHub caches and asynchronously recalculates contributor statistics.

ByeClaude checks **both** GitHub API endpoints when you pass `--github`:
- `/contributors` (REST list — updates quickly after a force-push)
- `/stats/contributors` (Insights graph — often returns HTTP 202 while recalculating)

GitHub's homepage **Contributors** sidebar is a separate cache that can lag behind both APIs. ByeClaude never silently renames your default branch or bypasses branch protection. If the sidebar stays stale after `/contributors` is clean, run:

```bash
byeclaude refresh https://github.com/OWNER/REPO
```

That briefly cycles your default branch through a disposable branch (leaving zero extra commits on `main`) to force GitHub to clear the sidebar cache.

---

## What ByeClaude is not

- Not a general-purpose AI attribution remover.
- Not a prose scrubber for mentions of Claude in commit messages.
- Not a tool that bypasses branch protection or silently overwrites collaborators' work.

---

## Development

```bash
git clone https://github.com/rahilanw4r/byeclaude.git
cd byeclaude
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"

python -m ruff format --check .
python -m ruff check .
python -m mypy src/byeclaude
python -m pytest --cov=byeclaude
python -m build
```

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md).
To report a security issue, see [SECURITY.md](SECURITY.md).
For release history, see [CHANGELOG.md](CHANGELOG.md).

## License

MIT License — see [LICENSE](LICENSE).

ByeClaude is an independent implementation and is not a fork of Declaude.
