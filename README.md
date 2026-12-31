<h1 align="center"><img src=".github/assets/header.svg" width="100%" alt="ByeClaude: Clean Claude credits from Git history" /></h1>

[![PyPI](https://img.shields.io/pypi/v/byeclaude.svg)](https://pypi.org/project/byeclaude/)
[![Python 3.10+](https://img.shields.io/pypi/pyversions/byeclaude.svg)](https://pypi.org/project/byeclaude/)
[![CI](https://github.com/rahilanw4r/byeclaude/actions/workflows/ci.yml/badge.svg)](https://github.com/rahilanw4r/byeclaude/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Remove Claude attribution from Git history and GitHub's Contributors graph.**

ByeClaude is a safe, cross-platform Python CLI that finds and removes `Co-authored-by: Claude` trailers (and optionally Claude-authored commits) from your GitHub repositories — with automatic verified backups, `--force-with-lease` protection, and a clean GitHub cache flush.

---

## Start here

**Use it**

Install from PyPI with `pip install byeclaude`, then follow "Quick start".

**Get the code**

```bash
git clone https://github.com/rahilanw4r/byeclaude.git
cd byeclaude
```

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
- Python 3.10+
- Git on your `PATH`
- *(Optional)* [GitHub CLI](https://cli.github.com/) (`gh auth login`) or `GITHUB_TOKEN` — only needed if you use `--refresh` to flush GitHub's Contributors sidebar cache

**Upgrade anytime:**

```bash
byeclaude upgrade
```

> **Windows tip:** If `byeclaude` isn't found after installing with `pip`, run `python -m byeclaude`.

---

## Quick start

```bash
# 1. Check a repo (read-only — changes nothing)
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
| `byeclaude rewrite [TARGET]` | Creates a verified backup, removes matching trailers, and asks before rewriting. Flags: `--dry-run`, `--include-tags`, `--rewrite-author`, `--publish`, `--refresh`, `--ref`, `--backup-dir`, `--remote`, `--yes`. |
| `byeclaude refresh [TARGET]` | Flushes GitHub's cached Contributors sidebar by toggling the default branch via a temporary branch (adds no commits to `main`). |
| `byeclaude verify [TARGET]` | Checks local history is clean. Add `--github` to check both `/contributors` and `/stats/contributors` APIs. |
| `byeclaude publish [TARGET]` | Pushes rewritten refs safely with `--force-with-lease`. |
| `byeclaude restore BUNDLE [REPO]` | Verifies a backup bundle and restores your original refs. |
| `byeclaude prevent` | Sets `includeCoAuthoredBy: false` in `~/.claude/settings.json` (`--status`, `--undo`). |
| `byeclaude upgrade` | Upgrades ByeClaude using `pipx`, `uv`, or `pip`. |
| `byeclaude version` | Prints the installed version. |

---

## Safety & recovery

- **Precise matching:** only removes structured `Co-authored-by: Claude <...@anthropic.com>` trailers — never touches ordinary mentions of Claude in commit messages or unrelated co-authors.
- **Preserves your work:** file contents, timestamps, unrelated trailers, merge commits, and unaffected commit SHAs stay intact.
- **Mandatory backup:** saved and SHA-256 verified in `~/.byeclaude/backups/<repo>/` before any rewrite. Revert anytime:
  ```bash
  byeclaude restore /path/to/backup.bundle /path/to/repo
  ```
- **Safe defaults:** blocks dirty working trees and shallow clones, asks for confirmation before rewriting or pushing, uses `--force-with-lease`, and never asks for tokens in CLI arguments.

> Rewriting Git history changes commit IDs. Only run ByeClaude on repositories you own or administer, and coordinate with collaborators before publishing.

---

## Help, Feedback & Support

Running into an issue, have an idea, or need quick help?

- **Bug reports & feature requests:** open an [Issue](https://github.com/rahilanw4r/byeclaude/issues)
- **Quick help / direct message:** [Telegram](https://t.me/RahilAnw4r)
- **Updates & feedback:** [X (Twitter)](https://x.com/RahilAnw4r) · [LinkedIn](https://www.linkedin.com/in/rahilanw4r)
- **Support the project:** [Buy Me a Coffee](https://buymeacoffee.com/rahilanwar)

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

<p align="center"><img src=".github/assets/footer.svg" width="100%" alt="Made by Rahil Anwar" /></p>
