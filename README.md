# ByeClaude

[![PyPI](https://img.shields.io/pypi/v/byeclaude.svg)](https://pypi.org/project/byeclaude/)
[![Python 3.10+](https://img.shields.io/pypi/pyversions/byeclaude.svg)](https://pypi.org/project/byeclaude/)
[![CI](https://github.com/rahilanw4r/byeclaude/actions/workflows/ci.yml/badge.svg)](https://github.com/rahilanw4r/byeclaude/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Remove Claude attribution from Git history and GitHub's Contributors graph.**

ByeClaude is a simple, safe Python CLI that finds and removes `Co-authored-by: Claude` trailers (and optionally Claude-authored commits) from your GitHub repositories — with automatic verified backups and `--force-with-lease` safety.

---

## Install

**Recommended (Linux, macOS, Windows):**

```bash
pipx install byeclaude
```

**Other options:**

```bash
# Using uv
uv tool install byeclaude

# Using pip (inside a virtual environment)
pip install byeclaude
```

**Requirements:**
- Python 3.10 or newer
- Git installed and on your `PATH`
- *(Optional)* [GitHub CLI](https://cli.github.com/) (`gh auth login`) or `GITHUB_TOKEN` if you want `--refresh` to flush GitHub's Contributors sidebar cache

**Upgrade anytime:**

```bash
byeclaude upgrade
```

> **Windows tip:** If the `byeclaude` command isn't found after installing with `pip`, run `python -m byeclaude` instead.

---

## Quick start

```bash
# 1. Check a repo without changing anything
byeclaude audit https://github.com/OWNER/REPO

# 2. Preview what will be removed (dry run)
byeclaude rewrite https://github.com/OWNER/REPO --dry-run

# 3. Clean history, update tags, push safely, and flush GitHub's Contributors cache
byeclaude rewrite https://github.com/OWNER/REPO --include-tags --publish --refresh

# (Optional) Also replace commits authored directly by Claude <noreply@anthropic.com>
byeclaude rewrite https://github.com/OWNER/REPO --include-tags --rewrite-author --publish --refresh

# 4. Stop Claude Code from adding attribution to future commits
byeclaude prevent
```

You can pass a **full GitHub URL**, **`OWNER/REPO`**, or a **local folder path**.

---

## Commands

| Command | What it does |
| --- | --- |
| `byeclaude audit [TARGET]` | Read-only scan for Claude co-author trailers and Claude-authored commits. |
| `byeclaude rewrite [TARGET]` | Backs up your repo, removes matching trailers, and asks before rewriting. Flags: `--dry-run`, `--include-tags`, `--rewrite-author`, `--publish`, `--refresh`, `--ref`, `--backup-dir`, `--remote`, `--yes`. |
| `byeclaude refresh [TARGET]` | Flushes GitHub's cached Contributors sidebar by cycling the default branch via a temporary branch (leaves zero extra commits on `main`). |
| `byeclaude verify [TARGET]` | Checks local history is clean. Add `--github` to check both `/contributors` and `/stats/contributors` APIs. |
| `byeclaude publish [TARGET]` | Pushes rewritten refs with `--force-with-lease` (never overwrites concurrent collaborator pushes). |
| `byeclaude restore BUNDLE [REPO]` | Verifies a backup bundle and restores your original refs. |
| `byeclaude prevent` | Sets `includeCoAuthoredBy: false` in `~/.claude/settings.json` (`--status`, `--undo`). |
| `byeclaude upgrade` | Upgrades ByeClaude using `pipx`, `uv`, or `pip`. |
| `byeclaude version` | Prints the installed version. |

---

## Safety & recovery

- **Precise matching:** only removes structured `Co-authored-by: Claude <...@anthropic.com>` trailers — never touches ordinary mentions of Claude in commit messages or unrelated co-authors.
- **Preserves your work:** file contents, timestamps, unrelated trailers, merge topology, and unaffected commit SHAs stay intact.
- **Verified backup every time:** saved to `~/.byeclaude/backups/<repo>/` before any rewrite. Revert anytime with:
  ```bash
  byeclaude restore /path/to/backup.bundle /path/to/repo
  ```
- **Safe defaults:** refuses dirty working trees and shallow clones, asks for confirmation before rewriting/pushing, uses `--force-with-lease`, and never asks for tokens in CLI arguments.

> Rewriting Git history changes commit IDs. Only run ByeClaude on repositories you own or administer, and coordinate with collaborators before publishing.

---

## Contact, Feedback & Support

Have a question, found a bug, or want to suggest an improvement? Open a [GitHub Issue](https://github.com/rahilanw4r/byeclaude/issues) or reach out directly:

- **GitHub:** https://github.com/rahilanw4r
- **X (Twitter):** https://x.com/RahilAnw4r
- **LinkedIn:** https://www.linkedin.com/in/rahilanw4r
- **Telegram:** https://t.me/RahilAnw4r
- **Buy Me a Coffee:** https://buymeacoffee.com/rahilanwar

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

MIT License — see [LICENSE](LICENSE). Independent implementation, not a fork of Declaude.
