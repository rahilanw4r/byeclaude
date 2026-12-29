# ByeClaude

[![PyPI](https://img.shields.io/pypi/v/byeclaude.svg)](https://pypi.org/project/byeclaude/)
[![Python 3.10+](https://img.shields.io/pypi/pyversions/byeclaude.svg)](https://pypi.org/project/byeclaude/)
[![CI](https://github.com/rahilanw4r/byeclaude/actions/workflows/ci.yml/badge.svg)](https://github.com/rahilanw4r/byeclaude/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Remove Claude attribution from Git history and GitHub's Contributors graph.**

---

## Install

```bash
pipx install byeclaude
```

*(Also works with `uv tool install byeclaude` or `pip install byeclaude`.)*

**Requirements:** Python 3.10+ and Git.
*(Optional: install [GitHub CLI](https://cli.github.com/) and run `gh auth login`, or set `GITHUB_TOKEN`, if you want `--refresh` to flush GitHub's Contributors sidebar cache.)*

To upgrade later:

```bash
byeclaude upgrade
```

On Windows, if `byeclaude` isn't on your `PATH`, use `python -m byeclaude`.

---

## Quick start

```bash
# 1. Check a repo without changing anything
byeclaude audit https://github.com/OWNER/REPO

# 2. Preview what will be removed
byeclaude rewrite https://github.com/OWNER/REPO --dry-run

# 3. Clean history, update tags, push safely, and flush GitHub's Contributors cache
byeclaude rewrite https://github.com/OWNER/REPO --include-tags --publish --refresh

# (Optional) Also replace commits authored directly by Claude <noreply@anthropic.com>
byeclaude rewrite https://github.com/OWNER/REPO --include-tags --rewrite-author --publish --refresh

# 4. Stop Claude Code from adding attribution to future commits
byeclaude prevent
```

You can also pass `OWNER/REPO` or a local folder path instead of a URL.

---

## Commands

| Command | What it does |
| --- | --- |
| `byeclaude audit [TARGET]` | Read-only scan for Claude co-author trailers and Claude-authored commits. |
| `byeclaude rewrite [TARGET]` | Creates a verified backup, removes matching trailers, and asks before rewriting. Flags: `--dry-run`, `--include-tags`, `--rewrite-author`, `--publish`, `--refresh`, `--ref`, `--backup-dir`, `--remote`, `--yes`. |
| `byeclaude refresh [TARGET]` | Flushes GitHub's cached Contributors sidebar by toggling the default branch via a temporary branch (adds no commits to `main`). |
| `byeclaude verify [TARGET]` | Checks local history is clean. Add `--github` to check both GitHub `/contributors` and `/stats/contributors` APIs. |
| `byeclaude publish [TARGET]` | Pushes rewritten refs using `--force-with-lease` (never overwrites concurrent collaborator pushes). |
| `byeclaude restore BUNDLE [REPO]` | Verifies a backup bundle and restores your original refs. |
| `byeclaude prevent` | Sets `includeCoAuthoredBy: false` in `~/.claude/settings.json` (`--status`, `--undo`). |
| `byeclaude upgrade` | Upgrades ByeClaude using `pipx`, `uv`, or `pip`. |
| `byeclaude version` | Prints the installed version. |

---

## Safety

- **Targeted matching only:** removes structured `Co-authored-by: Claude <...@anthropic.com>` trailers — never touches ordinary mentions of Claude in commit messages or unrelated co-authors.
- **Preserves your work:** file contents, timestamps, unrelated trailers, merge commits, and unaffected commit SHAs stay intact.
- **Verified backup every time:** saved to `~/.byeclaude/backups/<repo>/` before any rewrite. Revert anytime with:
  ```bash
  byeclaude restore /path/to/backup.bundle /path/to/repo
  ```
- **Safe defaults:** refuses dirty working trees and shallow clones, requires confirmation before rewriting/pushing, uses `--force-with-lease`, and never asks for tokens in CLI arguments.

> Rewriting Git history changes commit IDs. Only run this on repositories you own or administer, and coordinate with collaborators before publishing.

---

## Development

```bash
git clone https://github.com/rahilanw4r/byeclaude.git
cd byeclaude
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

ruff format --check . && ruff check . && mypy src/byeclaude && pytest --cov=byeclaude
```

See [CHANGELOG.md](CHANGELOG.md), [CONTRIBUTING.md](CONTRIBUTING.md), and [SECURITY.md](SECURITY.md).

## License

MIT — see [LICENSE](LICENSE). Independent implementation, not a fork of Declaude.
