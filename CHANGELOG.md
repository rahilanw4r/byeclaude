# Changelog

All notable changes to ByeClaude will be documented in this file.

This project is in early development. The changelog follows a simplified Keep a Changelog structure.

## [Unreleased]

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
