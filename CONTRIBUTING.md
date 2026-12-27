# Contributing to ByeClaude

Thank you for considering a contribution.

ByeClaude has a deliberately narrow purpose: remove Claude co-author attribution from a GitHub repository's Contributors graph. Keep pull requests aligned with that purpose.

## Before you start

- Read the [README](README.md), especially the safety model.
- Search existing issues before opening a new one.
- For substantial changes, open an issue first to discuss the approach.
- Never include repository credentials, access tokens, private keys, or private commit data in an issue or pull request.

## Development setup

ByeClaude targets Python 3.10+.

```bash
git clone https://github.com/rahilanw4r/byeclaude.git
cd byeclaude
python -m venv .venv
```

Activate the environment, then install development dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

Run checks:

```bash
pytest
ruff check .
ruff format --check .
mypy src/byeclaude
```

## Pull request expectations

- Keep changes focused and explain the user-facing impact.
- Add tests for behavior changes and bug fixes.
- Update documentation when commands or behavior change.
- Do not introduce destructive behavior without explicit scope, backup, confirmation, and recovery considerations.
- Do not silently broaden Claude attribution matching.
- Do not introduce telemetry, credential collection, or network calls without a documented need and clear user consent.

## Safety-critical code

Changes to commit matching, Git object rewriting, ref handling, backup/restore, or remote publishing require extra scrutiny. Tests should cover unrelated trailers, ordinary mentions of Claude, merge commits, unusual encodings, empty messages, and failure recovery as applicable.

A pull request that modifies history must demonstrate that file trees and non-target commit metadata are preserved according to the documented design.

## Code style

Use type hints, clear names, small units of behavior, and actionable error messages. Keep platform-specific behavior behind narrow abstractions. Prefer the standard library unless a dependency provides a clear, maintained advantage.

## License

By contributing, you agree that your contributions are made available under the repository's MIT License.
