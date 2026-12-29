# Changelog

All notable changes to ByeClaude will be documented in this file.

This project is in early development. The changelog follows a simplified Keep a Changelog structure.

## [Unreleased]

## [0.3.3] - 2026-12-30

### Changed
- Redesigned terminal UI (`src/byeclaude/output.py`) with rounded borders, aligned key-value summary blocks, restrained color palette, subject truncation, and crisp status symbols (`✓`, `⚠`, `→`).

## [0.3.2] - 2026-12-30

### Changed
- Added a clear green `All done!` summary panel at the end of `byeclaude rewrite --publish` showing rewritten commits, pushed refs, cache flush status, backup location, and next steps.

## [0.3.1] - 2026-12-30

### Changed
- Updated PyPI package README with simplified quick start, `--rewrite-author` docs, and contact/support links.
- Streamlined CI matrix to test Python 3.10–3.13 on Ubuntu, 3.10/3.12/3.13 on Windows, and 3.12 on macOS to avoid GitHub macOS runner queue timeouts.

## [0.3.0] - 2026-12-29

### Added
- Opt-in `--rewrite-author` flag on `byeclaude rewrite` to replace commits whose primary author or committer is `Claude <...@anthropic.com>` with the repository owner's Git identity while preserving original timestamps and file trees.
- `byeclaude rewrite` now reports any commits authored directly by Claude even when no `Co-authored-by:` trailers remain.

## [0.2.2] - 2026-12-29

### Fixed
- `byeclaude refresh` now reuses the base commit's author/committer identity when creating the disposable refresh commit, fixing `Author identity unknown` on machines without global `git user.name`/`user.email` configured.

## [0.2.1] - 2026-12-29

### Added
- `byeclaude refresh [TARGET]` command and `byeclaude rewrite --publish --refresh` flag to flush GitHub's cached homepage Contributors box by temporarily cycling the default branch through a disposable branch (leaving zero extra commits on `main`).
- Uses `GITHUB_TOKEN`, `GH_TOKEN`, or `gh auth token` automatically without requiring `gh` for non-refresh commands.

## [0.2.0] - 2026-12-29

### Added
- `byeclaude prevent` command (`--status`, `--undo`, `--settings`) to set `includeCoAuthoredBy: false` in `~/.claude/settings.json` atomically while preserving existing settings.
- `byeclaude upgrade` command that detects `pipx`, `uv`, or `pip` and runs the matching upgrade safely.
- `python -m byeclaude` support (`src/byeclaude/__main__.py`), especially helpful on Windows when `Scripts/` is not on `PATH`.
- Primary-author detection warning in `byeclaude audit` when a commit's main author is `Claude <...@anthropic.com>` (rather than a co-author trailer).
- Dual GitHub API checks in `byeclaude verify --github`, querying both `/contributors` (REST list) and `/stats/contributors` (Insights graph) separately to reflect GitHub's independent caches honestly.

## [0.1.4] - 2026-12-28

### Added
- `byeclaude verify` now accepts `OWNER/REPO` shorthand and full GitHub HTTPS/SSH URLs (plus placeholder prompting), matching `audit` and `rewrite`.

## [0.1.3] - 2026-12-28

### Fixed
- Fixed annotated tag rewriting when `--include-tags` is used: previously `_resolve_ref_updates` looked up the tag object SHA instead of recreating the tag object targeting the rewritten commit, leaving annotated tags pointing at the original dirty commits.

## [0.1.2] - 2026-12-28

### Added
- Support for full GitHub HTTPS and SSH repository URLs in `audit` and `rewrite`.
- Interactive prompt when a common placeholder target (such as `owner/repo` or `username/repo-name`) is passed.

## [0.1.1] - 2026-12-28

### Changed
- Upgraded `README.md` with PyPI badges, `pipx`/`uv`/`pip` installation instructions, command reference table, and quick-start workflow.
- Derived the GitHub API `User-Agent` header dynamically from `byeclaude.__version__`.
- Enforced `mypy src/byeclaude` and `pytest --cov=byeclaude` in the CI workflow.
- Added `*.bundle` and `.byeclaude/` to `.gitignore` to prevent committing local backups.

## [0.1.0] - 2026-12-28

### Added
- Modular package architecture: `matcher`, `models`, `exceptions`, `git`, `repository`, `target`, `audit`, `backup`, `recovery`, `rewrite`, `publishing`, `verification`, `github`, and `output`.
- Safe `OWNER/REPO` shorthand support in `audit` and `rewrite` (clones to an isolated temporary directory and cleans up automatically), plus optional `--publish` flow with `--force-with-lease` confirmation.
- Strict trailer-block-only matching and lossless byte-level trailer stripping (`src/byeclaude/matcher.py`).
- Repository inspection and safety guards blocking dirty working trees and shallow clones.
- Pure-Python Git object-level history rewrite engine preserving file trees, authors, committers, timestamps, merge topology, unrelated trailers, non-UTF-8 encodings, and unaffected commit SHAs.
- Verified Git bundle backup creation with SHA-256 metadata and atomic restore (including checked-out branches).
- Optional remote publishing with `git ls-remote` concurrent-change detection and explicit `--force-with-lease` guards.
- Local verification and GitHub contributor statistics API verification distinguishing HTTP 202 recalculation from clean state.
- CLI commands: `audit`, `rewrite`, `restore`, `publish`, `verify`, and `version`.
- Comprehensive unit and integration test suite using isolated temporary Git repositories.
- Initial repository documentation, MIT license, contribution guide, security policy, code of conduct, and cross-platform CI workflow.

### Fixed
- Fixed Ruff formatting issues across the codebase.
- Fixed `(?m)` multiline flag on `_CLAUDE_TRAILER` regex alias.
- Fixed `byeclaude --version` exit code by setting `invoke_without_command=True` on the Typer callback.
- Fixed restoring the currently checked-out branch by fetching bundle objects into a temporary ref namespace before atomic `git update-ref --stdin`.
