# Security

- Your token lives only in `workspace/.env` (file mode 600, git-ignored). It is sent only to Meta's API.
- `ANTHROPIC_API_KEY` is sent only to `api.anthropic.com`, together with your `1-resources/` text, to write ideas, captions and reply drafts.
- The dashboard server binds to `127.0.0.1` only; actions need a per-run token; `/file` serves only workspace media.
- `resources --scan` skips `.env*`, keys, credentials, `.git` and `node_modules`.

Found a vulnerability? Please report it privately via a [GitHub security advisory](https://github.com/DevRohan33/igautopilot/security/advisories/new)
or through the maintainer's site, [rohanparveag.in](https://rohanparveag.in), never as a public issue.
Maintainer: Rohan Parveag.
