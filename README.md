# Unclaude

**Remove Claude co-author attribution from a GitHub repository's Contributors graph.**

Unclaude is an independent, open-source command-line tool designed to help repository owners audit and remove Claude co-author trailers from Git history, safely publish rewritten history, and verify the result.

> **Important:** Rewriting Git history changes commit IDs. It affects every descendant commit of a modified commit and requires coordinated force-pushing. Back up your repository, understand the impact on collaborators, and review proposed changes before applying them. Only use Unclaude on repositories you own or administer.

## What it aims to do

- **Audit first:** identify commits containing Claude co-author attribution without modifying the repository.
- **Preview changes:** show what would be changed before rewriting history.
- **Preserve real authorship:** remove only targeted Claude co-author metadata while retaining commit messages, authorship, timestamps, file contents, and unrelated trailers wherever possible.
- **Back up before mutation:** create a recoverable backup before any history rewrite.
- **Make publishing explicit:** explain force-push implications and require clear confirmation before remote history is replaced.
- **Verify honestly:** inspect rewritten history and report what can—and cannot—be concluded about GitHub's Contributors graph.
- **Work across platforms:** target macOS, Linux, and Windows.

The initial release is focused exclusively on Claude co-author attribution. It is not a general-purpose AI attribution manager.

## Status

**Early development — not ready for production use.**

This repository is the foundation for Unclaude. The public CLI, history-rewrite engine, backup/restore workflow, and GitHub verification behavior are being developed and tested. Until those components are implemented and covered by tests, do not use this project to rewrite a real repository's history.

## How it will work

The intended workflow is deliberately conservative:

1. Validate the target repository and required tools.
2. Inspect repository state, remotes, branches, tags, and the working tree.
3. Scan reachable Git history for targeted Claude co-author trailers.
4. Present an audit and a dry-run plan.
5. Create and validate a backup.
6. Rewrite only matching commit metadata while preserving unrelated commit data.
7. Verify rewritten local refs and report remaining matches.
8. Publish rewritten refs only after explicit confirmation.
9. Check GitHub's available repository statistics and explain when recalculation is pending or the website graph may still be updating.

Matching rules will be documented and tested before the rewrite engine is considered stable. Unclaude must not remove arbitrary mentions of Claude from commit-message prose.

## Planned command-line interface

The following commands describe the intended interface; they are **not all implemented yet**.

```console
# Audit a repository without changing it
unclaude audit OWNER/REPO

# Preview the proposed cleanup
unclaude OWNER/REPO --dry-run

# Apply the cleanup after explicit confirmation
unclaude OWNER/REPO

# Show help and version information
unclaude --help
unclaude --version
```

The first usable release will prioritize a reliable audit and safe local rewrite. Remote publishing and GitHub graph verification will be added only when failure modes are handled and tested.

## Requirements

The planned runtime is Python 3.10 or newer. Git is required. GitHub operations will use supported authentication mechanisms and will not ask users to paste tokens into command arguments.

Installation instructions will be added once a version is published.

## Safety model

History rewriting is destructive to the published ref graph, even when the file tree is unchanged.

Before applying changes, Unclaude is intended to:

- refuse to operate on a dirty working tree unless a future, explicitly documented safe mode supports it;
- detect shallow clones and incomplete history;
- identify selected refs and explain what is in and out of scope;
- create a backup that can be independently verified;
- avoid deleting branches, tags, or remote refs outside the user's explicit scope;
- require confirmation before force-pushing;
- use force-with-lease semantics where supported;
- never silently disable branch protection or bypass repository policy;
- provide recovery instructions if any step fails.

Rewritten commits have new object IDs. Existing clones and open pull requests may need manual coordination. Branch protection, forks, releases, cached statistics, and refs the user cannot modify can affect the final result.

**A successful local rewrite does not guarantee that `@claude` immediately disappears from GitHub's website.** GitHub controls its contributor statistics and caching. Unclaude will distinguish local verification, remote publication, statistics API status, and website-visible results rather than presenting them as the same thing.

## Development

Clone the repository and create an isolated environment:

```bash
git clone https://github.com/rahilanw4r/unclaude.git
cd unclaude
python -m venv .venv
```

Activate the environment:

```bash
# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Install development dependencies once packaging is in place:

```bash
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
pytest
ruff check .
ruff format --check .
```

These commands describe the intended development workflow; packaging and tests are being established.

## Project principles

1. **Narrow purpose.** Solve Claude co-author attribution on GitHub Contributors graphs.
2. **Safety over convenience.** Never rewrite or publish history without clear scope, backup, and informed confirmation.
3. **Precision over broad matching.** Target structured co-author metadata, not ordinary message text.
4. **Transparency.** Explain every planned and completed mutation.
5. **Recoverability.** A backup is part of the operation, not an optional afterthought.
6. **Cross-platform behavior.** macOS, Linux, and Windows are first-class targets.
7. **Independent implementation.** Unclaude is developed independently; it does not claim to be the original Declaude project or a fork of it.

## Contributing

Contributions are welcome once the initial architecture and contribution guide are established. Until then, please open an issue to discuss significant changes. Safety-critical changes—especially matching rules, history rewriting, ref handling, backup, and force-push behavior—must include tests.

Do not submit real repository data, access tokens, private keys, or credential files in issues or pull requests.

## Security

Please do not report security vulnerabilities in public issues. A dedicated security reporting process will be added before the first production release. Until then, avoid sharing sensitive details publicly and contact the repository owner privately through GitHub.

## License

Unclaude is distributed under the MIT License. See [LICENSE](LICENSE).

---

Built as an independent implementation, with a focused purpose: clean up Claude co-author attribution without compromising repository integrity.
