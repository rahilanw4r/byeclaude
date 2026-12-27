# Security Policy

## Project status

ByeClaude is in early development and is not yet ready for production use. Do not rely on it to rewrite important repository history until a stable release and security review are available.

## Reporting a vulnerability

Please do not publish exploitable vulnerability details in public issues.

Until a private security advisory process is established, contact the repository owner through GitHub's private contact channels. Include the affected version or commit, impact, reproduction steps, and any relevant mitigations. Do not include live credentials or private repository data.

## Security expectations

ByeClaude is expected to:

- never request or log GitHub tokens unnecessarily;
- never embed credentials in command-line arguments, URLs, or logs;
- avoid shell=True and unsafe shell interpolation;
- validate repository paths, refs, and remote URLs;
- create and verify backups before destructive operations;
- require explicit confirmation before rewriting or force-pushing;
- use force-with-lease where supported;
- avoid disabling branch protection or bypassing repository policy;
- make network behavior and data sent to GitHub transparent.

Security reports will be acknowledged and assessed as project capacity permits.
